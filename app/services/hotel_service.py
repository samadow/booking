"""
Общие функции для отелей и номеров.
"""
from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.cache import cache
from app.models.enums import UserRole
from app.models.hotel import Hotel
from app.models.review import Review
from app.models.room import Room
from app.models.user import User


def get_hotel_or_404(db: Session, hotel_id: int) -> Hotel:
    hotel = db.get(Hotel, hotel_id)
    if hotel is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Отель не найден")
    return hotel


def get_room_or_404(db: Session, room_id: int) -> Room:
    room = db.get(Room, room_id)
    if room is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Номер не найден")
    return room


def check_hotel_owner(hotel: Hotel, user: User) -> None:
    """Изменять отель может только его владелец или админ."""
    if user.role != UserRole.ADMIN and hotel.owner_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Это не ваш отель")


def hotel_cache_key(hotel_id: int) -> str:
    return f"hotel:{hotel_id}"


def invalidate_hotel_cache(hotel_id: int) -> None:
    cache.delete(hotel_cache_key(hotel_id))


def update_hotel_rating(db: Session, hotel: Hotel) -> None:
    """Пересчитывает средний рейтинг и количество отзывов отеля."""
    avg, count = (
        db.query(func.avg(Review.rating), func.count(Review.id))
        .filter(Review.hotel_id == hotel.id)
        .one()
    )
    hotel.rating = round(float(avg), 1) if avg else 0
    hotel.reviews_count = count
    db.commit()
    invalidate_hotel_cache(hotel.id)
