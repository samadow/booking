from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, selectinload

from app.core.cache import cache
from app.core.deps import require_roles
from app.database import get_db
from app.models.booking import Booking
from app.models.enums import UserRole
from app.models.hotel import Hotel
from app.models.room import Room
from app.models.user import User
from app.schemas.hotel import HotelCreate, HotelDetail, HotelResponse, HotelUpdate
from app.services.booking_service import ACTIVE_STATUSES
from app.services.hotel_service import (
    check_hotel_owner,
    get_hotel_or_404,
    hotel_cache_key,
    invalidate_hotel_cache,
)

router = APIRouter(prefix="/hotels", tags=["Hotels"])

owner_or_admin = require_roles(UserRole.HOTEL_OWNER, UserRole.ADMIN)


@router.post("", response_model=HotelResponse, status_code=status.HTTP_201_CREATED)
def create_hotel(
    data: HotelCreate,
    user: User = Depends(owner_or_admin),
    db: Session = Depends(get_db),
):
    hotel = Hotel(**data.model_dump(), owner_id=user.id)
    db.add(hotel)
    db.commit()
    db.refresh(hotel)
    return hotel


@router.get("", response_model=list[HotelResponse])
def list_hotels(
    city: str | None = Query(default=None, description="Поиск по городу"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Hotel).options(selectinload(Hotel.rooms))
    if city:
        query = query.filter(Hotel.city.ilike(f"%{city.strip()}%"))
    return query.order_by(Hotel.rating.desc(), Hotel.id).offset(skip).limit(limit).all()


@router.get("/my", response_model=list[HotelResponse])
def my_hotels(user: User = Depends(owner_or_admin), db: Session = Depends(get_db)):
    return (
        db.query(Hotel)
        .options(selectinload(Hotel.rooms))
        .filter(Hotel.owner_id == user.id)
        .order_by(Hotel.id.desc())
        .all()
    )


@router.get("/{hotel_id}", response_model=HotelDetail)
def get_hotel(hotel_id: int, db: Session = Depends(get_db)):
    # Сначала смотрим в кэш (Redis)
    cached = cache.get(hotel_cache_key(hotel_id))
    if cached:
        return cached

    hotel = get_hotel_or_404(db, hotel_id)
    result = HotelDetail.model_validate(hotel).model_dump(mode="json")
    cache.set(hotel_cache_key(hotel_id), result, ttl=300)
    return result


@router.patch("/{hotel_id}", response_model=HotelResponse)
def update_hotel(
    hotel_id: int,
    data: HotelUpdate,
    user: User = Depends(owner_or_admin),
    db: Session = Depends(get_db),
):
    hotel = get_hotel_or_404(db, hotel_id)
    check_hotel_owner(hotel, user)

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(hotel, field, value)

    db.commit()
    db.refresh(hotel)
    invalidate_hotel_cache(hotel.id)
    return hotel


@router.delete("/{hotel_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_hotel(
    hotel_id: int,
    user: User = Depends(owner_or_admin),
    db: Session = Depends(get_db),
):
    hotel = get_hotel_or_404(db, hotel_id)
    check_hotel_owner(hotel, user)

    # Владелец не может удалить отель, если в нём есть будущие гости
    has_active = (
        db.query(Booking.id)
        .join(Room)
        .filter(
            Room.hotel_id == hotel.id,
            Booking.status.in_(ACTIVE_STATUSES),
            Booking.check_out >= date.today(),
        )
        .first()
    )
    if has_active and user.role != UserRole.ADMIN:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "В отеле есть активные бронирования")

    db.delete(hotel)
    db.commit()
    invalidate_hotel_cache(hotel_id)
