from pydantic import BaseModel

from app.schemas.common import UtcDatetime
from app.schemas.user import UserPublic


class MembershipOut(BaseModel):
    id: int
    group_id: int
    user: UserPublic
    status: str
    is_organiser: bool
    created_at: UtcDatetime
    updated_at: UtcDatetime
