from pydantic import BaseModel, ConfigDict

from app.schemas.common import UtcDatetime


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    display_name: str


class UserLoginInfo(UserPublic):
    email: str


class UserMe(UserLoginInfo):
    created_at: UtcDatetime
