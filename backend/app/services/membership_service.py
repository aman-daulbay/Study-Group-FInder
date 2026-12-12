from sqlalchemy import case, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.models import Membership, StudyGroup, User
from app.schemas.membership import MembershipOut
from app.services.errors import Conflict, Forbidden, NotFound
from app.services.group_service import approved_count, get_group_or_404, require_organiser

ACTIVE = ("pending", "approved")
ALREADY_ACTIVE = "You already have an active request or membership"
GROUP_FULL = "Group is full"


def _to_out(m: Membership, group: StudyGroup) -> MembershipOut:
    return MembershipOut(
        id=m.id,
        group_id=m.group_id,
        user=m.user,
        status=m.status,
        is_organiser=m.user_id == group.organiser_id,
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


def _own_row(db: Session, group_id: int, user_id: int) -> Membership | None:
    return db.scalar(select(Membership).where(Membership.group_id == group_id, Membership.user_id == user_id))


def join(db: Session, group_id: int, user: User) -> MembershipOut:
    group = get_group_or_404(db, group_id)
    row = _own_row(db, group_id, user.id)
    if row is not None and row.status in ACTIVE:  # includes the organiser (approved)
        raise Conflict(ALREADY_ACTIVE)
    # Advisory only; approve() is the real capacity guard.
    if approved_count(db, group_id) >= group.capacity:
        raise Conflict(GROUP_FULL)
    if row is None:
        row = Membership(group_id=group_id, user_id=user.id, status="pending")
        db.add(row)
    else:
        row.status = "pending"  # left / rejected -> pending, same row
    try:
        db.commit()
    except IntegrityError:  # concurrent duplicate join hit uq_memberships_group_id_user_id
        db.rollback()
        raise Conflict(ALREADY_ACTIVE)
    db.refresh(row)
    return _to_out(row, group)


def leave(db: Session, group_id: int, user: User) -> None:
    # Same lock order as _decide (group, then membership) so leave and approve cannot interleave or deadlock.
    group = get_group_or_404(db, group_id, lock=True)
    try:
        if group.organiser_id == user.id:
            raise Conflict("Organiser cannot leave the group; delete it instead")
        row = db.scalar(
            select(Membership).where(Membership.group_id == group_id, Membership.user_id == user.id).with_for_update()
        )
        if row is None or row.status not in ACTIVE:
            raise Conflict("You are not an active member of this group")
        row.status = "left"
        db.commit()
    except Exception:
        db.rollback()  # release the locks
        raise


def list_members(db: Session, group_id: int, user: User) -> list[MembershipOut]:
    group = get_group_or_404(db, group_id)
    row = _own_row(db, group_id, user.id)
    if group.organiser_id != user.id and (row is None or row.status != "approved"):
        raise Forbidden("Only the organiser and approved members can view members")
    stmt = (
        select(Membership)
        .options(joinedload(Membership.user))
        .where(Membership.group_id == group_id, Membership.status == "approved")
        .order_by(case((Membership.user_id == group.organiser_id, 0), else_=1), Membership.updated_at, Membership.id)
    )
    return [_to_out(m, group) for m in db.scalars(stmt)]


def list_requests(db: Session, group_id: int, user: User) -> list[MembershipOut]:
    group = get_group_or_404(db, group_id)
    require_organiser(group, user)
    stmt = (
        select(Membership)
        .options(joinedload(Membership.user))
        .where(Membership.group_id == group_id, Membership.status == "pending")
        .order_by(Membership.created_at, Membership.id)
    )
    return [_to_out(m, group) for m in db.scalars(stmt)]


def _decide(db: Session, group_id: int, membership_id: int, user: User, new_status: str) -> MembershipOut:
    # One transaction: lock the group row first so concurrent approvals are serialised.
    group = get_group_or_404(db, group_id, lock=True)
    try:
        # Organiser check first, so non-organisers cannot probe which request ids exist.
        require_organiser(group, user)
        # Must belong to the group in the path; otherwise 404 (does not reveal it exists).
        m = db.scalar(
            select(Membership)
            .where(Membership.id == membership_id, Membership.group_id == group_id)
            .with_for_update()
        )
        if m is None:
            raise NotFound("Request not found")
        if m.status != "pending":
            raise Conflict("Request is not pending")
        if new_status == "approved" and approved_count(db, group_id) >= group.capacity:
            raise Conflict(GROUP_FULL)
        m.status = new_status
        db.commit()
    except Exception:
        db.rollback()  # release the lock
        raise
    db.refresh(m)
    return _to_out(m, group)


def approve(db: Session, group_id: int, membership_id: int, user: User) -> MembershipOut:
    return _decide(db, group_id, membership_id, user, "approved")


def reject(db: Session, group_id: int, membership_id: int, user: User) -> MembershipOut:
    return _decide(db, group_id, membership_id, user, "rejected")
