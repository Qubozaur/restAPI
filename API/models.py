from datetime import datetime
from enum import Enum

from sqlalchemy import ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from API.database import Base


class Role(str, Enum):
    user = "user"
    admin = "admin"

class OrderStatus(str, Enum):
    pending = "pending"
    paid = "paid"
    cancelled = "cancelled"

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    role: Mapped[Role] = mapped_column(default=Role.user)
    hashed_pwd: Mapped[str]
    is_active: Mapped[bool] = mapped_column(default=True)
    orders: Mapped[list["Order"]] = relationship(back_populates="owner", cascade="all, delete-orphan")


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    product: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[int] 
    unit_price: Mapped[int]
    status: Mapped[OrderStatus] = mapped_column(default=OrderStatus.pending)
    created_at: Mapped[datetime] = mapped_column(server_default= func.now())

    owner: Mapped["User"] = relationship(back_populates="orders")

    @property
    def total(self) -> int:
        return self.quantity * self.unit_price
