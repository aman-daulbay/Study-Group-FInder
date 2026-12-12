from typing import Annotated

from fastapi import Depends, HTTPException, Path, Request, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import MAX_ID, decode_access_token
from app.models import User

DbSession = Annotated[Session, Depends(get_db)]
# Path ids are PostgreSQL INTEGER; out-of-range values are 422 instead of a DB overflow (500).
Id = Annotated[int, Path(ge=1, le=MAX_ID)]


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"})


def get_current_user(request: Request, db: DbSession) -> User:
    # Reads the header manually (not HTTPBearer) so a missing token is always 401.
    header = request.headers.get("Authorization")
    if not header:
        raise _unauthorized("Not authenticated")
    scheme, _, token = header.partition(" ")
    user_id = decode_access_token(token.strip()) if scheme.lower() == "bearer" else None
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise _unauthorized("Invalid or expired token")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
