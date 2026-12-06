from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from API.database import DbSession
from API.models import Product, Review, Role
from API.schemas import UNAUTHORIZED, ErrorOut, ReviewCreate, ReviewPage, ReviewResponse
from API.security import CurrentUser

router = APIRouter(prefix="/api/v1/products/{product_id}/reviews", tags=["reviews"])

PRODUCT_NOT_FOUND = {404: {"model": ErrorOut, "description": "Product does not exist."}}


def ensure_product_exists(product_id: int, db: Session) -> None:
    if db.get(Product, product_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Product not found")


@router.get("", response_model=ReviewPage, summary="List reviews of a product", responses=PRODUCT_NOT_FOUND)
def list_reviews(
    product_id: int,
    db: DbSession,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
):
    """Public, no token needed. Newest first."""
    ensure_product_exists(product_id, db)
    query = select(Review).where(Review.product_id == product_id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    reviews = db.scalars(
        query.order_by(Review.created_at.desc(), Review.id.desc()).offset((page - 1) * size).limit(size)
    ).all()
    return ReviewPage(items=reviews, total=total, page=page, size=size)


@router.post(
    "",
    response_model=ReviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Review a product",
    responses={
        **UNAUTHORIZED,
        **PRODUCT_NOT_FOUND,
        409: {"model": ErrorOut, "description": "You have already reviewed this product."},
    },
)
def create_review(product_id: int, data: ReviewCreate, response: Response, current: CurrentUser, db: DbSession):
    """One review per user per product."""
    ensure_product_exists(product_id, db)
    review = Review(**data.model_dump(), product_id=product_id, author_id=current.id)
    db.add(review)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already reviewed this product")
    db.refresh(review)
    response.headers["Location"] = f"/api/v1/products/{product_id}/reviews/{review.id}"
    return review


@router.delete(
    "/{review_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a review",
    responses={
        **UNAUTHORIZED,
        403: {"model": ErrorOut, "description": "You can only delete your own review."},
        404: {"model": ErrorOut, "description": "Review does not exist."},
    },
)
def delete_review(product_id: int, review_id: int, current: CurrentUser, db: DbSession):
    """Authors can delete their own review. Admins can delete any review."""
    review = db.get(Review, review_id)
    if review is None or review.product_id != product_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review not found")
    if review.author_id != current.id and current.role != Role.admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only delete your own review")
    db.delete(review)
    db.commit()
