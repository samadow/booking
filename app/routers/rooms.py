from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.database import get_db
from app.models.booking import Booking
from app.models.enums import RoomType, UserRole
from app.models.room import Room
from app.models.user import User
from app.schemas.room import RoomCreate, RoomResponse, RoomUpdate
from app.services.booking_service import ACTIVE_STATUSES
from app.services.hotel_service import (
    check_hotel_owner,
    get_hotel_or_404,
    get_room_or_404,
    invalidate_hotel_cache,
)

router = APIRouter(tags=["Rooms"])

owner_or_admin = require_roles(UserRole.HOTEL_OWNER, UserRole.ADMIN)

ROOM_TYPE_LABELS = {
    RoomType.SINGLE: "Одноместный",
    RoomType.DOUBLE: "Двухместный",
    RoomType.TWIN: "Две кровати",
    RoomType.SUITE: "Люкс",
    RoomType.FAMILY: "Семейный",
    RoomType.DELUXE: "Делюкс",
}


@router.get("/rooms/types")
def room_types():
    return [{"value": t.value, "label": label} for t, label in ROOM_TYPE_LABELS.items()]


@router.post("/hotels/{hotel_id}/rooms", response_model=RoomResponse, status_code=status.HTTP_201_CREATED)
def create_room(
    hotel_id: int,
    data: RoomCreate,
    user: User = Depends(owner_or_admin),
    db: Session = Depends(get_db),
):
    hotel = get_hotel_or_404(db, hotel_id)
    check_hotel_owner(hotel, user)

    room = Room(**data.model_dump(), hotel_id=hotel.id)
    db.add(room)
    db.commit()
    db.refresh(room)
    invalidate_hotel_cache(hotel.id)
    return room


@router.get("/hotels/{hotel_id}/rooms", response_model=list[RoomResponse])
def list_rooms(hotel_id: int, db: Session = Depends(get_db)):
    get_hotel_or_404(db, hotel_id)
    return db.query(Room).filter(Room.hotel_id == hotel_id).order_by(Room.price_per_night).all()


@router.get("/rooms/{room_id}", response_model=RoomResponse)
def get_room(room_id: int, db: Session = Depends(get_db)):
    return get_room_or_404(db, room_id)


@router.patch("/rooms/{room_id}", response_model=RoomResponse)
def update_room(
    room_id: int,
    data: RoomUpdate,
    user: User = Depends(owner_or_admin),
    db: Session = Depends(get_db),
):
    room = get_room_or_404(db, room_id)
    check_hotel_owner(room.hotel, user)

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(room, field, value)

    db.commit()
    db.refresh(room)
    invalidate_hotel_cache(room.hotel_id)
    return room


@router.delete("/rooms/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_room(
    room_id: int,
    user: User = Depends(owner_or_admin),
    db: Session = Depends(get_db),
):
    room = get_room_or_404(db, room_id)
    check_hotel_owner(room.hotel, user)

    has_active = (
        db.query(Booking.id)
        .filter(
            Booking.room_id == room.id,
            Booking.status.in_(ACTIVE_STATUSES),
            Booking.check_out >= date.today(),
        )
        .first()
    )
    if has_active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "У номера есть активные бронирования")

    hotel_id = room.hotel_id
    db.delete(room)
    db.commit()
    invalidate_hotel_cache(hotel_id)
