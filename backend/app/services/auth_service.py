from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import DUMMY_HASH, create_access_token, hash_password, verify_password
from app.models import User
from app.schemas.auth import LoginIn, RegisterIn
from app.services.errors import Conflict, ServiceError

EMAIL_TAKEN = "Email already registered"


class Unauthorized(ServiceError):
    status_code = 401


def register(db: Session, data: RegisterIn) -> User:
    if db.scalar(select(User.id).where(User.email == data.email)) is not None:
        raise Conflict(EMAIL_TAKEN)
    user = User(email=data.email, display_name=data.display_name, password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # concurrent register with the same email
        db.rollback()
        raise Conflict(EMAIL_TAKEN)
    db.refresh(user)
    return user


def login(db: Session, data: LoginIn) -> tuple[str, User]:
    user = db.scalar(select(User).where(User.email == data.email))
    # Same message for unknown email and wrong password.
    valid = verify_password(user.password_hash if user else DUMMY_HASH, data.password)
    if user is None or not valid:
        raise Unauthorized("Invalid email or password")
    return create_access_token(user.id), user
