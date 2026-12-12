from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.common import UtcDatetime
from app.schemas.user import UserPublic

Title = Annotated[str, StringConstraints(min_length=3, max_length=100)]
Subject = Annotated[str, StringConstraints(min_length=2, max_length=50)]
Description = Annotated[str, StringConstraints(max_length=1000)]
Capacity = Annotated[int, Field(ge=2, le=50)]


class GroupCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: Title
    subject: Subject
    description: Description = ""
    capacity: Capacity


class GroupUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    # Defaults are not validated: omitted -> unset (use exclude_unset); explicit null fails the type -> 422.
    title: Title = None
    subject: Subject = None
    description: Description = None
    capacity: Capacity = None


class GroupOut(BaseModel):
    id: int
    title: str
    subject: str
    description: str
    capacity: int
    approved_count: int
    organiser: UserPublic
    my_status: str | None
    is_organiser: bool
    created_at: UtcDatetime
    updated_at: UtcDatetime
