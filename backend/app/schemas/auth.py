import unicodedata
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, StringConstraints, field_validator

from app.schemas.common import NoNul
from app.schemas.user import UserLoginInfo

Password = Annotated[str, StringConstraints(strip_whitespace=False, min_length=8, max_length=128)]


def _has_visible_char(value: str) -> str:
    # Blocks names made only of spaces, zero-width or other control/format characters (category C*).
    if not any(not c.isspace() and not unicodedata.category(c).startswith("C") for c in value):
        raise ValueError("Display name must contain a visible character")
    return value


DisplayName = Annotated[str, StringConstraints(min_length=2, max_length=50), NoNul, AfterValidator(_has_visible_char)]


class _EmailIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: EmailStr

    @field_validator("email")
    @classmethod
    def _normalise_email(cls, value: str) -> str:
        if len(value) > 254:
            raise ValueError("Email must be at most 254 characters")
        return value.lower()


class RegisterIn(_EmailIn):
    password: Password
    display_name: DisplayName


class LoginIn(_EmailIn):
    password: Password


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserLoginInfo
