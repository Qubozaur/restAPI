from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from API.database import DbSession
from API.models import User
from API.schemas import ErrorOut, Token
from API.security import create_access_token, password_hash

router = APIRouter(prefix="/api/v1", tags=["auth"])


@router.post(
    "/token",
    response_model=Token,
    summary="Log in",
    description="The `username` field takes the user's email address (the field name is required by the OAuth2 standard).",
    responses={401: {"model": ErrorOut, "description": "Wrong email or password."}},
)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession):
    user = db.scalar(select(User).where(User.email == form.username))
    if user is None or not password_hash.verify(form.password, user.hashed_pwd):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(access_token=create_access_token(user.id))
