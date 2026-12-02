from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, selectinload

from app.core.cache import cache
from app.core.deps import require_roles
from app.database import get_db
from app.models.booking import Booking
from app.models.enums import BookingStatus, PaymentStatus, UserRole
from app.models.flight import ACTIVE_FLIGHT_STATUSES, Flight, FlightBooking
from app.models.hotel import Hotel
from app.models.payment import Payment
from app.models.review import Review
from app.models.room import Room
from app.models.user import User
from app.schemas.admin import AdminBookingUpdate, AdminUserUpdate, StatsResponse
from app.schemas.booking import BookingResponse
from app.schemas.flight import FlightBookingResponse, FlightCreate, FlightResponse, FlightUpdate
from app.schemas.hotel import HotelResponse
from app.schemas.user import UserResponse

# Все эндпоинты этого роутера доступны только админу
router = APIRouter(
    prefix="/admin",
    tags=["Admin Dashboard"],
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)


# ---------- Пользователи ----------

@router.get("/users", response_model=list[UserResponse])
def list_users(
    search: str | None = None,
    role: UserRole | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    query = db.query(User)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(or_(User.email.ilike(pattern), User.full_name.ilike(pattern)))
    if role:
        query = query.filter(User.role == role.value)
    return query.order_by(User.id.desc()).offset(skip).limit(limit).all()


@router.patch("/users/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    data: AdminUserUpdate,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Пользователь не найден")
    if user.id == admin.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Нельзя изменить свою роль или статус")

    if data.role is not None:
        user.role = data.role.value
    if data.is_active is not None:
        user.is_active = data.is_active

    db.commit()
    db.refresh(user)
    return user


# ---------- Отели ----------

@router.get("/hotels", response_model=list[HotelResponse])
def list_all_hotels(db: Session = Depends(get_db)):
    return db.query(Hotel).options(selectinload(Hotel.rooms)).order_by(Hotel.id.desc()).all()


# ---------- Бронирования ----------

@router.get("/bookings", response_model=list[BookingResponse])
def list_all_bookings(
    status_filter: BookingStatus | None = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    query = db.query(Booking)
    if status_filter:
        query = query.filter(Booking.status == status_filter.value)
    return query.order_by(Booking.id.desc()).offset(skip).limit(limit).all()


@router.patch("/bookings/{booking_id}", response_model=BookingResponse)
def update_booking_status(
    booking_id: int,
    data: AdminBookingUpdate,
    db: Session = Depends(get_db),
):
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Бронирование не найдено")
    booking.status = data.status.value
    db.commit()
    db.refresh(booking)
    return booking


# ---------- Авиарейсы ----------

@router.get("/flights", response_model=list[FlightResponse])
def list_flights(
    include_past: bool = False,
    db: Session = Depends(get_db),
):
    query = db.query(Flight).options(selectinload(Flight.bookings))
    if not include_past:
        query = query.filter(Flight.departure_at >= datetime.now())
    return query.order_by(Flight.departure_at).limit(500).all()


@router.post("/flights", response_model=FlightResponse, status_code=status.HTTP_201_CREATED)
def create_flight(data: FlightCreate, db: Session = Depends(get_db)):
    flight = Flight(**data.model_dump())
    db.add(flight)
    db.commit()
    db.refresh(flight)
    cache.delete("admin:stats")
    return flight


@router.patch("/flights/{flight_id}", response_model=FlightResponse)
def update_flight(flight_id: int, data: FlightUpdate, db: Session = Depends(get_db)):
    flight = db.get(Flight, flight_id)
    if flight is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Рейс не найден")

    changes = data.model_dump(exclude_unset=True)
    departure = changes.get("departure_at", flight.departure_at)
    arrival = changes.get("arrival_at", flight.arrival_at)
    if arrival <= departure:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Время прилёта должно быть позже вылета")

    booked = flight.seats_total - flight.seats_left
    if changes.get("seats_total") is not None and changes["seats_total"] < booked:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Уже продано {booked} мест — меньше нельзя")

    for key, value in changes.items():
        setattr(flight, key, value)
    db.commit()
    db.refresh(flight)
    return flight


@router.delete("/flights/{flight_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_flight(flight_id: int, db: Session = Depends(get_db)):
    flight = db.get(Flight, flight_id)
    if flight is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Рейс не найден")
    if any(b.status in ACTIVE_FLIGHT_STATUSES for b in flight.bookings):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "На рейс есть активные билеты — сначала отмените их"
        )
    db.delete(flight)
    db.commit()
    cache.delete("admin:stats")


@router.get("/flight-bookings", response_model=list[FlightBookingResponse])
def list_flight_bookings(
    status_filter: BookingStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
):
    query = db.query(FlightBooking)
    if status_filter:
        query = query.filter(FlightBooking.status == status_filter.value)
    return query.order_by(FlightBooking.id.desc()).limit(limit).all()


# ---------- Статистика ----------

@router.get("/stats", response_model=StatsResponse)
def stats(db: Session = Depends(get_db)):
    cached = cache.get("admin:stats")
    if cached:
        return cached

    users_by_role = dict(db.query(User.role, func.count(User.id)).group_by(User.role).all())
    bookings_by_status = dict(
        db.query(Booking.status, func.count(Booking.id)).group_by(Booking.status).all()
    )
    revenue = (
        db.query(func.coalesce(func.sum(Payment.amount), 0))
        .filter(Payment.status == PaymentStatus.SUCCEEDED.value)
        .scalar()
    )
    avg_rating = db.query(func.avg(Review.rating)).scalar()

    top_hotels = (
        db.query(Hotel.id, Hotel.name, Hotel.city, func.count(Booking.id).label("bookings"))
        .join(Room, Room.hotel_id == Hotel.id)
        .join(Booking, Booking.room_id == Room.id)
        .group_by(Hotel.id, Hotel.name, Hotel.city)
        .order_by(func.count(Booking.id).desc())
        .limit(5)
        .all()
    )

    result = {
        "users_total": sum(users_by_role.values()),
        "users_by_role": users_by_role,
        "hotels_total": db.query(func.count(Hotel.id)).scalar(),
        "rooms_total": db.query(func.count(Room.id)).scalar(),
        "bookings_total": sum(bookings_by_status.values()),
        "bookings_by_status": bookings_by_status,
        "revenue_total": float(revenue or 0),
        "reviews_total": db.query(func.count(Review.id)).scalar(),
        "average_rating": round(float(avg_rating), 2) if avg_rating else 0,
        "flights_total": db.query(func.count(Flight.id)).scalar(),
        "flight_bookings_total": db.query(func.count(FlightBooking.id)).scalar(),
        "top_hotels": [
            {"id": h.id, "name": h.name, "city": h.city, "bookings": h.bookings} for h in top_hotels
        ],
    }
    cache.set("admin:stats", result, ttl=60)
    return result
