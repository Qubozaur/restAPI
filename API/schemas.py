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


# PRODUCT
class ProductCreate(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"name": "Coffee mug", "description": "White, 300 ml.", "price": 2999, "stock": 50}]
        }
    )

    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=1000)
    price: int = Field(gt=0, description="Price in cents, e.g. 2999 = 29.99.")
    stock: int = Field(ge=0)


class ProductUpdate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"stock": 40}]})

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    price: int | None = Field(default=None, gt=0)
    stock: int | None = Field(default=None, ge=0)


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    price: int
    stock: int
    review_count: int
    average_rating: float | None
    created_at: datetime


class ProductPage(BaseModel):
    items: list[ProductResponse]
    total: int
    page: int
    size: int


# REVIEW
class ReviewCreate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"rating": 5, "comment": "Great mug, keeps coffee warm."}]})

    rating: int = Field(ge=1, le=5, description="From 1 to 5 stars.")
    comment: str = Field(default="", max_length=1000)


class ReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    author_id: int
    rating: int
    comment: str
    created_at: datetime


class ReviewPage(BaseModel):
    items: list[ReviewResponse]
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
