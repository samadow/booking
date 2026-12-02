from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database import get_db
from app.models.enums import UserRole
from app.models.flight import FlightBooking
from app.models.user import User
from app.schemas.flight import FlightBookingCreate, FlightBookingResponse, FlightResponse
from app.services import flight_service

router = APIRouter(prefix="/flights", tags=["Flights"])


@router.get("/cities", response_model=list[str])
def cities(db: Session = Depends(get_db)):
    """Города, между которыми есть рейсы."""
    return flight_service.flight_cities(db)


@router.get("/search", response_model=list[FlightResponse])
def search(
    from_city: str | None = None,
    to_city: str | None = None,
    date_: date | None = Query(default=None, alias="date"),
    passengers: int = Query(default=1, ge=1, le=9),
    db: Session = Depends(get_db),
):
    """Поиск рейсов. Без даты — ближайшие рейсы по направлению."""
    return flight_service.search_flights(db, from_city, to_city, date_, passengers)


# ---------- Бронирование билетов (до /{flight_id}, чтобы не перепутать пути) ----------

def get_flight_booking_or_404(db: Session, booking_id: int) -> FlightBooking:
    booking = db.get(FlightBooking, booking_id)
    if booking is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Билет не найден")
    return booking


@router.post("/bookings", response_model=FlightBookingResponse, status_code=status.HTTP_201_CREATED)
def book(
    data: FlightBookingCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return flight_service.create_flight_booking(db, user, data)


@router.get("/bookings/my", response_model=list[FlightBookingResponse])
def my_flight_bookings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return (
        db.query(FlightBooking)
        .filter(FlightBooking.user_id == user.id)
        .order_by(FlightBooking.id.desc())
        .all()
    )


@router.post("/bookings/{booking_id}/cancel", response_model=FlightBookingResponse)
def cancel(booking_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    booking = get_flight_booking_or_404(db, booking_id)
    if booking.user_id != user.id and user.role != UserRole.ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Нет доступа к этому билету")
    return flight_service.cancel_flight_booking(db, booking)


@router.get("/{flight_id}", response_model=FlightResponse)
def get_flight(flight_id: int, db: Session = Depends(get_db)):
    return flight_service.get_flight_or_404(db, flight_id)
