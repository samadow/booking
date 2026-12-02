"""
Логика авиабилетов: поиск рейсов, бронирование мест, отмена.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from app.models.enums import BookingStatus, PaymentStatus
from app.models.flight import ACTIVE_FLIGHT_STATUSES, Flight, FlightBooking
from app.models.user import User
from app.schemas.flight import FlightBookingCreate

# Разные написания городов (таджикский, узбекский, английский) → как в базе
CITY_ALIASES = {
    "Душанбе": ["dushanbe", "душанбе", "dyu"],
    "Худжанд": ["хуҷанд", "хучанд", "xujand", "khujand", "hujand", "худжанд", "lbd"],
    "Ташкент": ["тошкент", "тошканд", "toshkent", "tashkent", "toshkand", "tas"],
    "Самарканд": ["самарқанд", "samarkand", "samarqand", "skd"],
    "Бухара": ["бухоро", "buxoro", "bukhara", "buhara", "bukhoro", "bhk"],
    "Москва": ["маскав", "moscow", "moskva", "maskav", "mow", "vko", "svo", "dme"],
    "Стамбул": ["истанбул", "истамбул", "istanbul", "stambul", "ist"],
    "Дубай": ["дубаи", "dubai", "dubay", "dxb"],
}


def normalize_city(city: str) -> str:
    value = city.strip().lower()
    for name, aliases in CITY_ALIASES.items():
        if value == name.lower() or value in aliases:
            return name
    return city.strip()


def flight_cities(db: Session) -> list[str]:
    cities = {c for (c,) in db.query(Flight.from_city).distinct()}
    cities |= {c for (c,) in db.query(Flight.to_city).distinct()}
    return sorted(cities)


def search_flights(
    db: Session,
    from_city: str | None = None,
    to_city: str | None = None,
    day: date | None = None,
    passengers: int = 1,
    limit: int = 50,
) -> list[Flight]:
    """Рейсы в будущем; если указан день — только в этот день."""
    query = db.query(Flight).options(selectinload(Flight.bookings))
    if from_city:
        query = query.filter(Flight.from_city.ilike(f"%{normalize_city(from_city)}%"))
    if to_city:
        query = query.filter(Flight.to_city.ilike(f"%{normalize_city(to_city)}%"))

    now = datetime.now()
    if day:
        start = datetime.combine(day, datetime.min.time())
        query = query.filter(Flight.departure_at >= max(start, now),
                             Flight.departure_at < start + timedelta(days=1))
    else:
        query = query.filter(Flight.departure_at >= now)

    flights = query.order_by(Flight.departure_at).limit(limit * 3).all()
    return [f for f in flights if f.seats_left >= passengers][:limit]


def get_flight_or_404(db: Session, flight_id: int) -> Flight:
    flight = db.get(Flight, flight_id)
    if flight is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Рейс не найден")
    return flight


def create_flight_booking(db: Session, user: User, data: FlightBookingCreate) -> FlightBooking:
    # with_for_update блокирует рейс в PostgreSQL, чтобы два человека не заняли последние места
    flight = db.query(Flight).filter(Flight.id == data.flight_id).with_for_update().first()
    if flight is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Рейс не найден")
    if flight.departure_at <= datetime.now():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Этот рейс уже вылетел")

    taken = (
        db.query(func.coalesce(func.sum(FlightBooking.passengers), 0))
        .filter(FlightBooking.flight_id == flight.id, FlightBooking.status.in_(ACTIVE_FLIGHT_STATUSES))
        .scalar()
    )
    if flight.seats_total - taken < data.passengers:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Недостаточно мест: осталось {max(flight.seats_total - taken, 0)}"
        )

    names = data.passenger_names[: data.passengers]
    if len(names) < data.passengers:
        if not names:
            names.append(user.full_name)
        names += [f"Пассажир {i + 1}" for i in range(len(names), data.passengers)]

    booking = FlightBooking(
        user_id=user.id,
        flight_id=flight.id,
        passengers=data.passengers,
        passenger_names=names,
        total_price=Decimal(str(flight.price)) * data.passengers,
        status=BookingStatus.PENDING.value,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return booking


def cancel_flight_booking(db: Session, booking: FlightBooking) -> FlightBooking:
    if booking.status not in ACTIVE_FLIGHT_STATUSES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Этот билет нельзя отменить")
    if booking.flight.departure_at <= datetime.now():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Нельзя отменить билет после вылета")

    booking.status = BookingStatus.CANCELLED.value
    for payment in booking.payments:
        if payment.status == PaymentStatus.SUCCEEDED:
            payment.status = PaymentStatus.REFUNDED.value
        elif payment.status == PaymentStatus.PENDING:
            payment.status = PaymentStatus.FAILED.value

    db.commit()
    db.refresh(booking)
    return booking
