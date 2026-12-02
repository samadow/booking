from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_roles
from app.database import get_db
from app.models.booking import Booking
from app.models.enums import UserRole
from app.models.room import Room
from app.models.user import User
from app.schemas.booking import BookingCreate, BookingResponse
from app.services import booking_service
from app.services.hotel_service import check_hotel_owner, get_hotel_or_404

router = APIRouter(prefix="/bookings", tags=["Booking System"])


def get_booking_or_404(db: Session, booking_id: int) -> Booking:
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Бронирование не найдено")
    return booking


@router.post("", response_model=BookingResponse, status_code=status.HTTP_201_CREATED)
def create_booking(
    data: BookingCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return booking_service.create_booking(db, user, data)


@router.get("/my", response_model=list[BookingResponse])
def my_bookings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """История бронирований текущего пользователя."""
    return (
        db.query(Booking)
        .filter(Booking.user_id == user.id)
        .order_by(Booking.created_at.desc(), Booking.id.desc())
        .all()
    )


@router.get("/hotel/{hotel_id}", response_model=list[BookingResponse])
def hotel_bookings(
    hotel_id: int,
    user: User = Depends(require_roles(UserRole.HOTEL_OWNER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    """Бронирования отеля — для владельца."""
    hotel = get_hotel_or_404(db, hotel_id)
    check_hotel_owner(hotel, user)
    return (
        db.query(Booking)
        .join(Room)
        .filter(Room.hotel_id == hotel_id)
        .order_by(Booking.check_in.desc())
        .all()
    )


@router.get("/{booking_id}", response_model=BookingResponse)
def get_booking(
    booking_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = get_booking_or_404(db, booking_id)
    is_guest = booking.user_id == user.id
    is_hotel_owner = booking.room.hotel.owner_id == user.id
    if not (is_guest or is_hotel_owner or user.role == UserRole.ADMIN):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Нет доступа к этому бронированию")
    return booking


@router.post("/{booking_id}/cancel", response_model=BookingResponse)
def cancel_booking(
    booking_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = get_booking_or_404(db, booking_id)
    if booking.user_id != user.id and user.role != UserRole.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Нет доступа к этому бронированию")
    return booking_service.cancel_booking(db, booking)
