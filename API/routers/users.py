from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from API.database import DbSession
from API.models import Role, User
from API.schemas import UNAUTHORIZED, ErrorOut, UserCreate, UserPage, UserResponse, UserUpdate
from API.security import CurrentUser, password_hash, require_admin

router = APIRouter(prefix="/api/v1/users", tags=["users"])

NOT_FOUND = {404: {"model": ErrorOut, "description": "User does not exist or you have no access to it."}}
CONFLICT = {409: {"model": ErrorOut, "description": "Email is already registered."}}


def get_accessible_user(user_id: int, current: User, db: Session) -> User:
    user = db.get(User, user_id)
    if user is None or (user.id != current.id and current.role != Role.admin):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return user


def commit_or_409(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")


@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
    responses=CONFLICT,
)
def create_user(data: UserCreate, response: Response, db: DbSession):
    """Creates an account with the `user` role. No token needed."""
    user = User(name=data.name, email=data.email, hashed_pwd=password_hash.hash(data.password))
    db.add(user)
    commit_or_409(db)
    db.refresh(user)
    response.headers["Location"] = f"{router.prefix}/{user.id}"
    return user


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get the logged-in user",
    responses=UNAUTHORIZED,
)
def get_me(current: CurrentUser):
    return current


@router.get(
    "",
    response_model=UserPage,
    dependencies=[Depends(require_admin)],
    summary="List all users",
    responses={**UNAUTHORIZED, 403: {"model": ErrorOut, "description": "Admins only."}},
)
def list_users(
    db: DbSession,
    page: int = Query(1, ge=1, description="Page number, starting from 1."),
    size: int = Query(20, ge=1, le=100, description="Users per page."),
):
    """Admin only. Returns users sorted by ID."""
    total = db.scalar(select(func.count()).select_from(User))
    users = db.scalars(select(User).order_by(User.id).offset((page - 1) * size).limit(size)).all()
    return UserPage(items=users, total=total, page=page, size=size)


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    summary="Get a user",
    responses={**UNAUTHORIZED, **NOT_FOUND},
)
def get_user(user_id: int, current: CurrentUser, db: DbSession):
    """Users can only get their own account. Admins can get any account."""
    return get_accessible_user(user_id, current, db)


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    summary="Update a user",
    responses={**UNAUTHORIZED, **NOT_FOUND, **CONFLICT},
)
def update_user(user_id: int, data: UserUpdate, current: CurrentUser, db: DbSession):
    """
    Changes only the fields you send, e.g. `{"name": "New name"}` keeps the email and password.
    Fields sent as `null` are ignored. Same access rules as getting a user.
    """
    user = get_accessible_user(user_id, current, db)
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    if "password" in changes:
        changes["hashed_pwd"] = password_hash.hash(changes.pop("password"))
    for field, value in changes.items():
        setattr(user, field, value)
    commit_or_409(db)
    db.refresh(user)
    return user


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a user",
    responses={**UNAUTHORIZED, **NOT_FOUND},
)
def delete_user(user_id: int, current: CurrentUser, db: DbSession):
    """Same access rules as getting a user."""
    user = get_accessible_user(user_id, current, db)
    db.delete(user)
    db.commit()
