import os
from datetime import datetime, timedelta, timezone
from typing import Annotated
from enum import Enum

import jwt
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import String, create_engine, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker


load_dotenv()
SECRET_KEY = os.environ["SECRET_KEY"]
ALGORITHM = os.environ.get("ALGORITHM", "HS256")
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///users.db")
TOKEN_EXPIRES_MINUTES = 30

password_hash = PasswordHash.recommended()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/token")

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autoflush=False, bind=engine) 


# DATABASE SCHEMA MODEL 
class Base(DeclarativeBase):
    pass

class Role(str, Enum):
    user = "user"
    admin = "admin"


class User(Base):
    __tablename__= "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    role: Mapped[Role] = mapped_column(default=Role.user)
    hashed_pwd: Mapped[str]
    is_active: Mapped[bool] = mapped_column(default=True)

Base.metadata.create_all(engine)


# API SCHEMATICS PYDANTIC YEAH 
class UserCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"name": "Alice", "email": "alice@example.com", "password": "correct-horse-battery"}]
        }
    )

    name: str = Field(min_length=1, max_length=100)
    email: EmailStr = Field(description="Must be unique. Used to log in.")
    password: str = Field(min_length=12, max_length=128)


class UserUpdate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"name": "New name"}]})

    name: str | None = Field(default=None, min_length=1, max_length=100)
    email: EmailStr | None = None
    password: str | None = Field(default=None, min_length=12, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    role: Role
    is_active: bool


class UserPage(BaseModel):
    items: list[UserResponse]
    total: int
    page: int
    size: int


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ErrorOut(BaseModel):
    detail: str


UNAUTHORIZED = {401: {"model": ErrorOut, "description": "Missing or invalid token."}}
NOT_FOUND = {404: {"model": ErrorOut, "description": "User does not exist or you have no access to it."}}
CONFLICT = {409: {"model": ErrorOut, "description": "Email is already registered."}}


# DEPENDENCIES AND SECURITY NICE ONE 
def get_db():
    with SessionLocal() as db:
        yield db
    
DbSession = Annotated[Session, Depends(get_db)]

CREDENTIALS_ERROR = HTTPException(
    status.HTTP_401_UNAUTHORIZED,
    "Could not verify credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


def create_access_token(user_id: int) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_EXPIRES_MINUTES)
    return jwt.encode({"sub": str(user_id), "exp": expire}, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(token: Annotated[str, Depends(oauth2_scheme)], db: DbSession) -> User:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise CREDENTIALS_ERROR
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise CREDENTIALS_ERROR
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(current: CurrentUser) -> User:
    if current.role != Role.admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin only")
    return current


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


# API ENDPOINTS
router = APIRouter(prefix="/api/v1")

@router.post(
    "/token",
    response_model=Token,
    tags=["auth"],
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


@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["users"],
    summary="Register a new user",
    responses=CONFLICT,
)
def create_user(data: UserCreate, response: Response, db: DbSession):
    """Creates an account with the `user` role. No token needed."""
    user = User(name=data.name, email=data.email, hashed_pwd=password_hash.hash(data.password))
    db.add(user)
    commit_or_409(db)
    db.refresh(user)
    response.headers["Location"] = f"{router.prefix}/users/{user.id}"
    return user


@router.get(
    "/users/me",
    response_model=UserResponse,
    tags=["users"],
    summary="Get the logged-in user",
    responses=UNAUTHORIZED,
)
def get_me(current: CurrentUser):
    return current


@router.get(
    "/users",
    response_model=UserPage,
    dependencies=[Depends(require_admin)],
    tags=["users"],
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
    "/users/{user_id}",
    response_model=UserResponse,
    tags=["users"],
    summary="Get a user",
    responses={**UNAUTHORIZED, **NOT_FOUND},
)
def get_user(user_id: int, current: CurrentUser, db: DbSession):
    """Users can only get their own account. Admins can get any account."""
    return get_accessible_user(user_id, current, db)


@router.patch(
    "/users/{user_id}",
    response_model=UserResponse,
    tags=["users"],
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
    "/users/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["users"],
    summary="Delete a user",
    responses={**UNAUTHORIZED, **NOT_FOUND},
)
def delete_user(user_id: int, current: CurrentUser, db: DbSession):
    """Same access rules as getting a user."""
    user = get_accessible_user(user_id, current, db)
    db.delete(user)
    db.commit()

app = FastAPI(
    title="Users API",
    version="1.0.0",
    description="""
User accounts with JWT authentication.

**How to log in:**
1. Register with `POST /api/v1/users`.
2. Get a token from `POST /api/v1/token` (valid for 30 minutes).
3. Send it as `Authorization: Bearer <token>`, or click **Authorize** above.
""",
    openapi_tags=[
        {"name": "auth", "description": "Logging in."},
        {"name": "users", "description": "Registering and managing user accounts."},
    ],
)
app.include_router(router)


@app.get("/", include_in_schema=False)
def root():
    return {"message": "welcome"}
