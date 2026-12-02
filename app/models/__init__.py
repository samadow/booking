# Импортируем все модели, чтобы SQLAlchemy и Alembic знали о всех таблицах
from app.models.user import User
from app.models.hotel import Hotel
from app.models.room import Room
from app.models.booking import Booking
from app.models.payment import Payment
from app.models.review import Review
from app.models.flight import Flight, FlightBooking

__all__ = ["User", "Hotel", "Room", "Booking", "Payment", "Review", "Flight", "FlightBooking"]
