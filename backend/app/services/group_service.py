from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Membership, StudyGroup, User
from app.schemas.group import GroupCreate, GroupOut, GroupUpdate
from app.services.errors import Conflict, Forbidden, NotFound

GROUP_NOT_FOUND = "Group not found"
ORGANISER_ONLY = "Only the organiser can do this"


def approved_count(db: Session, group_id: int) -> int:
    return db.scalar(
        select(func.count()).where(Membership.group_id == group_id, Membership.status == "approved")
    )


def _query(user_id: int) -> Select:
    """Groups with approved_count and the caller's status, in one query."""
    count = (
        select(func.count())
        .where(Membership.group_id == StudyGroup.id, Membership.status == "approved")
        .correlate(StudyGroup)
        .scalar_subquery()
    )
    my_status = (
        select(Membership.status)
        .where(Membership.group_id == StudyGroup.id, Membership.user_id == user_id)
        .correlate(StudyGroup)
        .scalar_subquery()
    )
    return select(StudyGroup, count, my_status).options(joinedload(StudyGroup.organiser))


def _to_out(row, user_id: int) -> GroupOut:
    group, count, status = row
    return GroupOut(
        id=group.id,
        title=group.title,
        subject=group.subject,
        description=group.description,
        capacity=group.capacity,
        approved_count=count,
        organiser=group.organiser,
        my_status=status,
        is_organiser=group.organiser_id == user_id,
        created_at=group.created_at,
        updated_at=group.updated_at,
    )


def _newest_first(stmt: Select) -> Select:
    return stmt.order_by(StudyGroup.created_at.desc(), StudyGroup.id.desc())


def get_group_or_404(db: Session, group_id: int, *, lock: bool = False) -> StudyGroup:
    stmt = select(StudyGroup).where(StudyGroup.id == group_id)
    group = db.scalar(stmt.with_for_update() if lock else stmt)
    if group is None:
        raise NotFound(GROUP_NOT_FOUND)
    return group


def require_organiser(group: StudyGroup, user: User) -> None:
    if group.organiser_id != user.id:
        raise Forbidden(ORGANISER_ONLY)


def get_group_out(db: Session, group_id: int, user: User) -> GroupOut:
    row = db.execute(_query(user.id).where(StudyGroup.id == group_id)).one_or_none()
    if row is None:
        raise NotFound(GROUP_NOT_FOUND)
    return _to_out(row, user.id)


def list_groups(db: Session, user: User, subject: str | None) -> list[GroupOut]:
    stmt = _query(user.id)
    if subject:  # already trimmed by the router; empty = no filter
        stmt = stmt.where(func.lower(StudyGroup.subject) == subject.lower())
    return [_to_out(row, user.id) for row in db.execute(_newest_first(stmt))]


def list_my_groups(db: Session, user: User) -> list[GroupOut]:
    mine = select(Membership.group_id).where(Membership.user_id == user.id)
    stmt = _newest_first(_query(user.id).where(StudyGroup.id.in_(mine)))
    return [_to_out(row, user.id) for row in db.execute(stmt)]


def create_group(db: Session, user: User, data: GroupCreate) -> GroupOut:
    group = StudyGroup(organiser_id=user.id, **data.model_dump())
    db.add(group)
    db.flush()
    # Organiser counts toward capacity: approved membership in the same transaction.
    db.add(Membership(group_id=group.id, user_id=user.id, status="approved"))
    db.commit()
    return get_group_out(db, group.id, user)


def update_group(db: Session, group_id: int, user: User, data: GroupUpdate) -> GroupOut:
    changes = data.model_dump(exclude_unset=True)
    # Lock the group row so a concurrent approve cannot slip past the capacity check.
    group = get_group_or_404(db, group_id, lock=True)
    require_organiser(group, user)
    if "capacity" in changes and changes["capacity"] < approved_count(db, group_id):
        db.rollback()
        raise Conflict("Capacity cannot be below the number of approved members")
    for field, value in changes.items():
        setattr(group, field, value)
    db.commit()
    return get_group_out(db, group_id, user)


def delete_group(db: Session, group_id: int, user: User) -> None:
    group = get_group_or_404(db, group_id)
    require_organiser(group, user)
    db.delete(group)  # memberships go via ON DELETE CASCADE
    db.commit()
