from fastapi import APIRouter, Response, status

from app.core.deps import CurrentUser, DbSession
from app.schemas.membership import MembershipOut
from app.services import membership_service

router = APIRouter(prefix="/groups/{group_id}", tags=["memberships"])


@router.post("/join", response_model=MembershipOut, status_code=status.HTTP_201_CREATED)
def join(group_id: int, user: CurrentUser, db: DbSession):
    return membership_service.join(db, group_id, user)


@router.post("/leave", status_code=status.HTTP_204_NO_CONTENT)
def leave(group_id: int, user: CurrentUser, db: DbSession):
    membership_service.leave(db, group_id, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/members", response_model=list[MembershipOut])
def members(group_id: int, user: CurrentUser, db: DbSession):
    return membership_service.list_members(db, group_id, user)


@router.get("/requests", response_model=list[MembershipOut])
def requests(group_id: int, user: CurrentUser, db: DbSession):
    return membership_service.list_requests(db, group_id, user)


@router.post("/requests/{membership_id}/approve", response_model=MembershipOut)
def approve(group_id: int, membership_id: int, user: CurrentUser, db: DbSession):
    return membership_service.approve(db, group_id, membership_id, user)


@router.post("/requests/{membership_id}/reject", response_model=MembershipOut)
def reject(group_id: int, membership_id: int, user: CurrentUser, db: DbSession):
    return membership_service.reject(db, group_id, membership_id, user)
