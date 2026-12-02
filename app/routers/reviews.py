from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database import get_db
from app.models.booking import Booking
from app.models.enums import BookingStatus, UserRole
from app.models.review import Review
from app.models.user import User
from app.schemas.review import ReviewCreate, ReviewResponse
from app.services.hotel_service import get_hotel_or_404, update_hotel_rating

router = APIRouter(prefix="/reviews", tags=["Reviews & Ratings"])


@router.post("", response_model=ReviewResponse, status_code=status.HTTP_201_CREATED)
def create_review(
    data: ReviewCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = db.get(Booking, data.booking_id)
    if booking is None or booking.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Бронирование не найдено")

    # Отзыв можно оставить только после проживания
    finished = booking.status in (BookingStatus.CONFIRMED, BookingStatus.COMPLETED)
    if not finished or booking.check_out > date.today():
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Отзыв можно оставить только после завершения проживания",
        )

    if booking.review is not None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Вы уже оставили отзыв на это бронирование")

    hotel = booking.room.hotel
    review = Review(
        user_id=user.id,
        hotel_id=hotel.id,
        booking_id=booking.id,
        rating=data.rating,
        comment=data.comment.strip(),
    )
    booking.status = BookingStatus.COMPLETED.value
    db.add(review)
    db.commit()

    update_hotel_rating(db, hotel)
    db.refresh(review)
    return review


@router.get("/hotel/{hotel_id}", response_model=list[ReviewResponse])
def hotel_reviews(
    hotel_id: int,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    get_hotel_or_404(db, hotel_id)
    return (
        db.query(Review)
        .filter(Review.hotel_id == hotel_id)
        .order_by(Review.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.delete("/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_review(
    review_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    review = db.get(Review, review_id)
    if review is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Отзыв не найден")
    if review.user_id != user.id and user.role != UserRole.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Нельзя удалить чужой отзыв")

    hotel = review.hotel
    db.delete(review)
    db.commit()
    update_hotel_rating(db, hotel)
