from fastapi import APIRouter, status

from app.core.deps import CurrentUser, DbSession
from app.schemas.auth import LoginIn, RegisterIn, TokenOut
from app.schemas.user import UserMe
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserMe, status_code=status.HTTP_201_CREATED)
def register(data: RegisterIn, db: DbSession):
    return auth_service.register(db, data)


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: DbSession):
    token, user = auth_service.login(db, data)
    return TokenOut(access_token=token, user=user)


@router.get("/me", response_model=UserMe)
def me(user: CurrentUser):
    return user
