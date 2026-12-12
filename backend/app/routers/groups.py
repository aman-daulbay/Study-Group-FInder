from typing import Annotated

from fastapi import APIRouter, Query, Response, status
from pydantic import StringConstraints

from app.core.deps import CurrentUser, DbSession, Id
from app.schemas.group import GroupCreate, GroupOut, GroupUpdate
from app.schemas.common import NoNul
from app.services import group_service

router = APIRouter(prefix="/groups", tags=["groups"])

SubjectFilter = Annotated[str, StringConstraints(strip_whitespace=True, max_length=50), NoNul]


@router.get("", response_model=list[GroupOut])
def list_groups(user: CurrentUser, db: DbSession, subject: Annotated[SubjectFilter | None, Query()] = None):
    return group_service.list_groups(db, user, subject)


@router.post("", response_model=GroupOut, status_code=status.HTTP_201_CREATED)
def create_group(data: GroupCreate, user: CurrentUser, db: DbSession):
    return group_service.create_group(db, user, data)


@router.get("/{group_id}", response_model=GroupOut)
def get_group(group_id: Id, user: CurrentUser, db: DbSession):
    return group_service.get_group_out(db, group_id, user)


@router.patch("/{group_id}", response_model=GroupOut)
def update_group(group_id: Id, data: GroupUpdate, user: CurrentUser, db: DbSession):
    return group_service.update_group(db, group_id, user, data)


@router.delete("/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_group(group_id: Id, user: CurrentUser, db: DbSession):
    group_service.delete_group(db, group_id, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
