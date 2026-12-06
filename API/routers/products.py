from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session, selectinload

from API.database import DbSession
from API.models import Order, Product
from API.schemas import UNAUTHORIZED, ErrorOut, ProductCreate, ProductPage, ProductResponse, ProductUpdate
from API.security import require_admin

router = APIRouter(prefix="/api/v1/products", tags=["products"])

ADMIN_ONLY = {**UNAUTHORIZED, 403: {"model": ErrorOut, "description": "Admins only."}}
PRODUCT_NOT_FOUND = {404: {"model": ErrorOut, "description": "Product does not exist."}}


def get_product_or_404(product_id: int, db: Session) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")
    return product


@router.get("", response_model=ProductPage, summary="List products")
def list_products(
    db: DbSession,
    q: str | None = Query(None, max_length=100, description="Search by product name."),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
):
    """Public, no token needed. Sorted by name."""
    query = select(Product)
    if q:
        query = query.where(Product.name.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    products = db.scalars(
        query.options(selectinload(Product.reviews))
        .order_by(Product.name)
        .offset((page - 1) * size)
        .limit(size)
    ).all()
    return ProductPage(items=products, total=total, page=page, size=size)


@router.get("/{product_id}", response_model=ProductResponse, summary="Get a product", responses=PRODUCT_NOT_FOUND)
def get_product(product_id: int, db: DbSession):
    """Public, no token needed."""
    return get_product_or_404(product_id, db)


@router.post(
    "",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
    summary="Add a product",
    responses=ADMIN_ONLY,
)
def create_product(data: ProductCreate, response: Response, db: DbSession):
    """Admin only."""
    product = Product(**data.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    response.headers["Location"] = f"{router.prefix}/{product.id}"
    return product


@router.patch(
    "/{product_id}",
    response_model=ProductResponse,
    dependencies=[Depends(require_admin)],
    summary="Update a product",
    responses={**ADMIN_ONLY, **PRODUCT_NOT_FOUND},
)
def update_product(product_id: int, data: ProductUpdate, db: DbSession):
    """Admin only. Changes only the fields you send."""
    product = get_product_or_404(product_id, db)
    for field, value in data.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(product, field, value)
    db.commit()
    db.refresh(product)
    return product


@router.delete(
    "/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
    summary="Delete a product",
    responses={
        **ADMIN_ONLY,
        **PRODUCT_NOT_FOUND,
        409: {"model": ErrorOut, "description": "Product has orders. Set its stock to 0 instead."},
    },
)
def delete_product(product_id: int, db: DbSession):
    """Admin only. Also deletes the product's reviews. Products that were ordered can't be deleted."""
    product = get_product_or_404(product_id, db)
    if db.scalar(select(exists().where(Order.product_id == product_id))):
        raise HTTPException(status.HTTP_409_CONFLICT, "Product has orders. Set its stock to 0 instead")
    db.delete(product)
    db.commit()
