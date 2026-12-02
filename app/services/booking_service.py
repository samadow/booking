"""
Логика бронирования: проверка дат, пересечений и расчёт стоимости.
"""
from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.booking import Booking
from app.models.enums import BookingStatus, PaymentStatus
from app.models.room import Room
from app.models.user import User
from app.schemas.booking import BookingCreate

# Только эти брони "занимают" номер
ACTIVE_STATUSES = (BookingStatus.PENDING.value, BookingStatus.CONFIRMED.value)
MAX_NIGHTS = 30


def validate_dates(check_in: date, check_out: date) -> None:
    if check_in < date.today():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Дата заезда не может быть в прошлом")
    if check_out <= check_in:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Дата выезда должна быть позже даты заезда")
    if (check_out - check_in).days > MAX_NIGHTS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Максимум {MAX_NIGHTS} ночей")


def booked_room_ids(check_in: date, check_out: date):
    """
    SELECT room_id всех броней, которые пересекаются с периодом.

    Две брони пересекаются, если:
        старая.check_in < новая.check_out  И  старая.check_out > новая.check_in
    (выезд и заезд в один день — НЕ пересечение)
    """
    return select(Booking.room_id).where(
        Booking.status.in_(ACTIVE_STATUSES),
        Booking.check_in < check_out,
        Booking.check_out > check_in,
    )


def is_room_available(db: Session, room_id: int, check_in: date, check_out: date) -> bool:
    overlap = (
        db.query(Booking.id)
        .filter(
            Booking.room_id == room_id,
            Booking.status.in_(ACTIVE_STATUSES),
            Booking.check_in < check_out,
            Booking.check_out > check_in,
        )
        .first()
    )
    return overlap is None


def calculate_total_price(price_per_night, check_in: date, check_out: date) -> Decimal:
    nights = (check_out - check_in).days
    return Decimal(str(price_per_night)) * nights


def create_booking(db: Session, user: User, data: BookingCreate) -> Booking:
    validate_dates(data.check_in, data.check_out)

    # with_for_update блокирует строку номера в PostgreSQL,
    # чтобы два человека одновременно не забронировали один номер
    room = db.query(Room).filter(Room.id == data.room_id).with_for_update().first()
    if room is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Номер не найден")

    if data.guests > room.capacity:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Номер вмещает максимум {room.capacity} гостей",
        )

    if not is_room_available(db, room.id, data.check_in, data.check_out):
        raise HTTPException(status.HTTP_409_CONFLICT, "Номер уже забронирован на эти даты")

    booking = Booking(
        user_id=user.id,
        room_id=room.id,
        check_in=data.check_in,
        check_out=data.check_out,
        guests=data.guests,
        total_price=calculate_total_price(room.price_per_night, data.check_in, data.check_out),
        status=BookingStatus.PENDING.value,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return booking


def cancel_booking(db: Session, booking: Booking) -> Booking:
    if booking.status not in ACTIVE_STATUSES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Это бронирование нельзя отменить")
    if booking.check_in <= date.today():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Нельзя отменить бронирование после даты заезда")

    booking.status = BookingStatus.CANCELLED.value

    # Возвращаем деньги за оплаченные платежи
    for payment in booking.payments:
        if payment.status == PaymentStatus.SUCCEEDED:
            payment.status = PaymentStatus.REFUNDED.value
        elif payment.status == PaymentStatus.PENDING:
            payment.status = PaymentStatus.FAILED.value

    db.commit()
    db.refresh(booking)
    return booking
