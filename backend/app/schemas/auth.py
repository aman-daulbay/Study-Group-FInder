from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, StringConstraints, field_validator

from app.schemas.user import UserLoginInfo

Password = Annotated[str, StringConstraints(strip_whitespace=False, min_length=8, max_length=128)]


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
    display_name: Annotated[str, StringConstraints(min_length=2, max_length=50)]


class LoginIn(_EmailIn):
    password: Password


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserLoginInfo
