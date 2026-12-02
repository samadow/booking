from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.enums import BookingStatus

# Только эти брони занимают места в самолёте
ACTIVE_FLIGHT_STATUSES = (BookingStatus.PENDING.value, BookingStatus.CONFIRMED.value)


class Flight(Base):
    """Авиарейс. Время вылета/прилёта — местное время аэропортов."""

    __tablename__ = "flights"

    id = Column(Integer, primary_key=True, index=True)
    flight_number = Column(String(10), nullable=False)          # "SZ 201"
    airline = Column(String(100), nullable=False)               # "Somon Air"
    from_city = Column(String(100), nullable=False, index=True)
    from_airport = Column(String(3), nullable=False)            # IATA код: DYU
    to_city = Column(String(100), nullable=False, index=True)
    to_airport = Column(String(3), nullable=False)
    departure_at = Column(DateTime, nullable=False, index=True)
    arrival_at = Column(DateTime, nullable=False)
    price = Column(Numeric(10, 2), nullable=False)              # цена за 1 пассажира
    seats_total = Column(Integer, nullable=False, default=150)
    baggage_kg = Column(Integer, nullable=False, default=20)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    bookings = relationship("FlightBooking", back_populates="flight", cascade="all, delete-orphan")

    @property
    def seats_left(self) -> int:
        taken = sum(b.passengers for b in self.bookings if b.status in ACTIVE_FLIGHT_STATUSES)
        return max(self.seats_total - taken, 0)

    @property
    def duration_minutes(self) -> int:
        return int((self.arrival_at - self.departure_at).total_seconds() // 60)


class FlightBooking(Base):
    """Бронирование авиабилета (один заказ — один или несколько пассажиров)."""

    __tablename__ = "flight_bookings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    flight_id = Column(Integer, ForeignKey("flights.id", ondelete="CASCADE"), nullable=False, index=True)
    passengers = Column(Integer, nullable=False, default=1)
    passenger_names = Column(JSON, nullable=False, default=list)
    total_price = Column(Numeric(10, 2), nullable=False)
    status = Column(String(20), nullable=False, default=BookingStatus.PENDING.value)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="flight_bookings")
    flight = relationship("Flight", back_populates="bookings")
    payments = relationship("Payment", back_populates="flight_booking", cascade="all, delete-orphan")

    @property
    def guest_name(self) -> str:
        return self.user.full_name if self.user else ""
