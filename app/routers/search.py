from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session, contains_eager

from app.database import get_db
from app.models.hotel import Hotel
from app.models.room import Room
from app.schemas.hotel import HotelSearchResult
from app.schemas.room import RoomResponse
from app.services.booking_service import booked_room_ids, validate_dates
from app.services.hotel_service import get_hotel_or_404

router = APIRouter(prefix="/search", tags=["Search & Availability"])


@router.get("/cities")
def popular_cities(db: Session = Depends(get_db)):
    """Список городов и количество отелей в каждом."""
    rows = (
        db.query(Hotel.city, func.count(Hotel.id).label("hotels"))
        .group_by(Hotel.city)
        .order_by(func.count(Hotel.id).desc())
        .all()
    )
    return [{"city": city, "hotels": count} for city, count in rows]


@router.get("/hotels", response_model=list[HotelSearchResult])
def search_hotels(
    city: str | None = None,
    check_in: date | None = None,
    check_out: date | None = None,
    guests: int = Query(default=1, ge=1, le=20),
    min_price: float | None = Query(default=None, ge=0),
    max_price: float | None = Query(default=None, ge=0),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    stars: int | None = Query(default=None, ge=1, le=5),
    sort: Literal["rating", "price_asc", "price_desc"] = "rating",
    db: Session = Depends(get_db),
):
    """
    Ищем подходящие НОМЕРА, а потом группируем их по отелям.
    Номер подходит, если: вмещает гостей, цена в диапазоне и он свободен на даты.
    """
    if (check_in is None) != (check_out is None):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Укажите обе даты: заезд и выезд")

    query = (
        db.query(Room)
        .join(Room.hotel)
        .options(contains_eager(Room.hotel))
        .filter(Room.capacity >= guests)
    )

    if city:
        query = query.filter(Hotel.city.ilike(f"%{city.strip()}%"))
    if min_price is not None:
        query = query.filter(Room.price_per_night >= min_price)
    if max_price is not None:
        query = query.filter(Room.price_per_night <= max_price)
    if min_rating is not None:
        query = query.filter(Hotel.rating >= min_rating)
    if stars is not None:
        query = query.filter(Hotel.stars >= stars)
    if check_in and check_out:
        validate_dates(check_in, check_out)
        query = query.filter(Room.id.not_in(booked_room_ids(check_in, check_out)))

    # Группируем номера по отелям
    grouped: dict[int, dict] = {}
    for room in query.all():
        item = grouped.setdefault(room.hotel_id, {"hotel": room.hotel, "prices": []})
        item["prices"].append(float(room.price_per_night))

    results = []
    for item in grouped.values():
        result = HotelSearchResult.model_validate(item["hotel"])
        result.min_price = min(item["prices"])
        result.available_rooms = len(item["prices"])
        results.append(result)

    if sort == "price_asc":
        results.sort(key=lambda h: h.min_price)
    elif sort == "price_desc":
        results.sort(key=lambda h: h.min_price, reverse=True)
    else:
        results.sort(key=lambda h: (h.rating, h.reviews_count), reverse=True)

    return results


@router.get("/hotels/{hotel_id}/rooms", response_model=list[RoomResponse])
def available_rooms(
    hotel_id: int,
    check_in: date,
    check_out: date,
    guests: int = Query(default=1, ge=1, le=20),
    db: Session = Depends(get_db),
):
    """Свободные номера отеля на выбранные даты."""
    get_hotel_or_404(db, hotel_id)
    validate_dates(check_in, check_out)

    return (
        db.query(Room)
        .filter(
            Room.hotel_id == hotel_id,
            Room.capacity >= guests,
            Room.id.not_in(booked_room_ids(check_in, check_out)),
        )
        .order_by(Room.price_per_night)
        .all()
    )
