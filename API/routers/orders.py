from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from API.database import DbSession
from API.models import Order, OrderStatus, Product, Role, User
from API.schemas import ErrorOut, OrderCreate, OrderPage, OrderResponse, UNAUTHORIZED
from API.security import CurrentUser

router = APIRouter(prefix="/api/v1/orders", tags=["orders"])

ORDER_NOT_FOUND = {404: {"model": ErrorOut, "description": "Order does not exist or belongs to someone else."}}


def get_accessible_order(order_id: int, current: User, db: Session) -> Order:
    order = db.get(Order, order_id)
    if order is None or (order.owner_id != current.id and current.role != Role.admin):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Order not found")
    return order


@router.post(
    "",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an order",
    responses={
        **UNAUTHORIZED,
        404: {"model": ErrorOut, "description": "Product does not exist."},
        409: {"model": ErrorOut, "description": "Not enough stock."},
    },
)
def create_order(data: OrderCreate, response: Response, current: CurrentUser, db: DbSession):
    """Takes the current price from the product and reserves the ordered quantity from its stock."""
    product = db.get(Product, data.product_id)
    if product is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")

    reserved = db.execute(
        update(Product)
        .where(Product.id == product.id, Product.stock >= data.quantity)
        .values(stock=Product.stock - data.quantity)
    )
    if reserved.rowcount == 0:
        raise HTTPException(status.HTTP_409_CONFLICT, "Not enough stock")

    order = Order(owner_id=current.id, product_id=product.id, quantity=data.quantity, unit_price=product.price)
    db.add(order)
    db.commit()
    db.refresh(order)
    response.headers["Location"] = f"{router.prefix}/{order.id}"
    return order


@router.get(
    "",
    response_model=OrderPage,
    summary="List my orders",
    responses=UNAUTHORIZED
)
def list_my_orders(current: CurrentUser, db: DbSession, page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100)):
    """Returns only the logged-in user's orders, newest first."""
    query = select(Order).where(Order.owner_id == current.id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    orders = db.scalars(
        query.options(selectinload(Order.product)).order_by(Order.id.desc()).offset((page - 1) * size).limit(size)
    ).all()
    return OrderPage(items=orders, total=total, page=page, size=size)


@router.get(
    "/{order_id}",
    response_model=OrderResponse,
    summary="Get an order",
    responses={**UNAUTHORIZED, **ORDER_NOT_FOUND}
)
def get_order(order_id: int, current: CurrentUser, db: DbSession):
    return get_accessible_order(order_id, current, db)


@router.post(
    "/{order_id}/cancel",
    response_model=OrderResponse,
    summary="Cancel an order",
    responses={
        **UNAUTHORIZED,
        **ORDER_NOT_FOUND,
        409: {"model": ErrorOut, "description": "Only pending orders can be cancelled."},
    },
)
def cancel_order(order_id: int, current: CurrentUser, db: DbSession):
    """Puts the ordered quantity back into the product's stock."""
    order = get_accessible_order(order_id, current, db)
    if order.status != OrderStatus.pending:
        raise HTTPException(status.HTTP_409_CONFLICT, "Only pending orders can be cancelled")
    order.status = OrderStatus.cancelled
    db.execute(
        update(Product).where(Product.id == order.product_id).values(stock=Product.stock + order.quantity)
    )
    db.commit()
    db.refresh(order)
    return order