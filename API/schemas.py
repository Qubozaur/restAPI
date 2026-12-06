from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from API.models import Role, OrderStatus


# USER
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


# ORDER
class OrderCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={"examples": [{"product": "Coffe mug", "quantity": 2, "unit_price": 500}]}
    )
    product: str = Field(min_length=1, max_length=200)
    quantity: int = Field(ge=1, le=100)
    unit_price: int = Field(gt=0, description="Price in cents e.g. 500 = 5.00.")


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    product: str
    quantity: int
    unit_price: int
    total: int
    status: OrderStatus
    created_at: datetime


class OrderPage(BaseModel):
    items: list[OrderResponse]
    total: int
    page: int
    size: int


# TOKENS 
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ErrorOut(BaseModel):
    detail: str


UNAUTHORIZED = {401: {"model": ErrorOut, "description": "Missing or invalid token."}}
