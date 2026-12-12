from fastapi import APIRouter

from app.core.deps import CurrentUser, DbSession
from app.schemas.group import GroupOut
from app.services import group_service

router = APIRouter(prefix="/me", tags=["me"])


@router.get("/groups", response_model=list[GroupOut])
def my_groups(user: CurrentUser, db: DbSession):
    return group_service.list_my_groups(db, user)
