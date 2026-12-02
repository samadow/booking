"""
MCP сервер StayHub — даёт ИИ "инструменты" для работы с бронированием.

Его используют:
  1. Чат на сайте (app/routers/ai.py) — подключается к серверу внутри процесса
     и передаёт инструменты в Groq (Llama).
  2. Claude Desktop / Claude Code — запускают сервер командой
     `python -m mcp_server` (см. README).

Авторизация:
  - Чат на сайте сам подставляет токен пользователя в параметр auth_token
    (ИИ этот параметр не видит и не может подделать).
  - Для Claude Desktop можно указать MCP_USER_EMAIL в env — тогда инструменты
    работают от имени этого пользователя.
"""
import os
from datetime import date

from fastapi import HTTPException
from mcp.server.mcpserver import MCPServer
from sqlalchemy.orm import Session

from app.core.cache import is_token_blacklisted
from app.core.security import ACCESS, decode_token
from app.database import SessionLocal
from app.models.booking import Booking
from app.models.flight import Flight, FlightBooking
from app.models.hotel import Hotel
from app.models.room import Room
from app.models.user import User
from app.schemas.booking import BookingCreate
from app.schemas.flight import FlightBookingCreate
from app.services import booking_service, flight_service
from app.services.booking_service import booked_room_ids, validate_dates

# Импорт всех моделей, чтобы SQLAlchemy знал о связях (Payment, Review ...)
import app.models  # noqa: F401,E402

mcp = MCPServer(
    "stayhub-booking",
    instructions=(
        "Инструменты сайта StayHub: отели (поиск, номера, свободные даты, бронирование) и "
        "авиабилеты (поиск рейсов, покупка и отмена билетов). Даты в формате YYYY-MM-DD."
    ),
)

# Имя скрытого параметра, который подставляет бэкенд
AUTH_PARAM = "auth_token"


class ToolError(Exception):
    """Понятная ошибка, которую ИИ покажет пользователю."""


def _current_user(db: Session, auth_token: str | None) -> User:
    """Находит пользователя по токену (сайт) или по MCP_USER_EMAIL (Claude Desktop)."""
    user = None
    if auth_token:
        payload = decode_token(auth_token, ACCESS)
        if is_token_blacklisted(payload["jti"]):
            raise ToolError("Сессия истекла, войдите на сайт снова")
        user = db.get(User, int(payload["sub"]))
    elif email := os.getenv("MCP_USER_EMAIL"):
        user = db.query(User).filter(User.email == email).first()

    if user is None or not user.is_active:
        raise ToolError("Нужно войти в аккаунт (Войти / Login), чтобы выполнить это действие")
    return user


def _run(fn):
    """Открывает сессию БД, выполняет функцию и превращает ошибки в {'error': ...}."""
    db = SessionLocal()
    try:
        return fn(db)
    except ToolError as e:
        return {"error": str(e)}
    except HTTPException as e:
        return {"error": str(e.detail)}
    except ValueError as e:
        return {"error": f"Неверные данные: {e}"}
    finally:
        db.close()


# Разные написания городов (Тошкент, Toshkent → Ташкент) — общий словарь в flight_service
_normalize_city = flight_service.normalize_city


def _date(value: str, field: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ToolError(f"{field}: дата должна быть в формате YYYY-MM-DD, получено '{value}'")


def _room_dict(room: Room) -> dict:
    return {
        "room_id": room.id,
        "name": room.name,
        "type": room.room_type,
        "price_per_night": float(room.price_per_night),
        "capacity": room.capacity,
        "amenities": room.amenities or [],
    }


def _booking_dict(b: Booking) -> dict:
    return {
        "booking_id": b.id,
        "hotel": b.room.hotel.name,
        "city": b.room.hotel.city,
        "room": b.room.name,
        "check_in": b.check_in.isoformat(),
        "check_out": b.check_out.isoformat(),
        "nights": b.nights,
        "guests": b.guests,
        "total_price": float(b.total_price),
        "status": b.status,
    }


# ------------------------------------------------------------------ инструменты


@mcp.tool()
def list_cities() -> dict:
    """Список городов, где есть отели, и количество отелей в каждом."""

    def work(db: Session):
        from sqlalchemy import func

        rows = db.query(Hotel.city, func.count(Hotel.id)).group_by(Hotel.city).all()
        return {"cities": [{"city": c, "hotels": n} for c, n in rows]}

    return _run(work)


@mcp.tool()
def search_hotels(
    city: str | None = None,
    check_in: str | None = None,
    check_out: str | None = None,
    guests: int = 1,
    max_price: float | None = None,
) -> dict:
    """Поиск отелей. city — город (можно часть названия). check_in/check_out — даты
    YYYY-MM-DD (если указаны, показываются только отели со свободными номерами).
    max_price — максимальная цена за ночь."""

    def work(db: Session):
        query = db.query(Room).join(Room.hotel).filter(Room.capacity >= guests)
        if city:
            query = query.filter(Hotel.city.ilike(f"%{_normalize_city(city)}%"))
        if max_price is not None:
            query = query.filter(Room.price_per_night <= max_price)
        if check_in or check_out:
            if not (check_in and check_out):
                raise ToolError("Укажите обе даты: check_in и check_out")
            ci, co = _date(check_in, "check_in"), _date(check_out, "check_out")
            validate_dates(ci, co)
            query = query.filter(Room.id.not_in(booked_room_ids(ci, co)))

        hotels: dict[int, dict] = {}
        for room in query.all():
            h = room.hotel
            item = hotels.setdefault(h.id, {
                "hotel_id": h.id, "name": h.name, "city": h.city, "address": h.address,
                "stars": h.stars, "rating": round(h.rating, 1), "min_price": None,
                "available_rooms": 0,
            })
            price = float(room.price_per_night)
            item["min_price"] = price if item["min_price"] is None else min(item["min_price"], price)
            item["available_rooms"] += 1

        result = sorted(hotels.values(), key=lambda x: x["rating"], reverse=True)[:10]
        if not result:
            # Ничего не нашли — подскажем, в каких городах отели есть
            cities = [c for (c,) in db.query(Hotel.city).distinct().all()]
            return {"hotels": [], "count": 0, "available_cities": cities,
                    "hint": "Отелей по этому запросу нет. Предложи пользователю эти города."}
        return {"hotels": result, "count": len(hotels)}

    return _run(work)


@mcp.tool()
def get_hotel_rooms(hotel_id: int) -> dict:
    """Информация об отеле и все его номера с ценами (без учёта дат)."""

    def work(db: Session):
        hotel = db.get(Hotel, hotel_id)
        if hotel is None:
            raise ToolError(f"Отель {hotel_id} не найден")
        return {
            "hotel_id": hotel.id, "name": hotel.name, "city": hotel.city,
            "address": hotel.address, "stars": hotel.stars,
            "rating": round(hotel.rating, 1), "description": hotel.description[:400],
            "rooms": [_room_dict(r) for r in sorted(hotel.rooms, key=lambda r: r.price_per_night)],
        }

    return _run(work)


@mcp.tool()
def check_availability(hotel_id: int, check_in: str, check_out: str, guests: int = 1) -> dict:
    """Свободные номера отеля на даты check_in..check_out (YYYY-MM-DD) с итоговой ценой."""

    def work(db: Session):
        if db.get(Hotel, hotel_id) is None:
            raise ToolError(f"Отель {hotel_id} не найден")
        ci, co = _date(check_in, "check_in"), _date(check_out, "check_out")
        validate_dates(ci, co)
        rooms = (
            db.query(Room)
            .filter(
                Room.hotel_id == hotel_id,
                Room.capacity >= guests,
                Room.id.not_in(booked_room_ids(ci, co)),
            )
            .order_by(Room.price_per_night)
            .all()
        )
        nights = (co - ci).days
        return {
            "nights": nights,
            "free_rooms": [
                {**_room_dict(r), "total_price": float(r.price_per_night) * nights} for r in rooms
            ],
        }

    return _run(work)


@mcp.tool()
def my_bookings(auth_token: str | None = None) -> dict:
    """Бронирования текущего пользователя (нужен вход в аккаунт)."""

    def work(db: Session):
        user = _current_user(db, auth_token)
        items = (
            db.query(Booking)
            .filter(Booking.user_id == user.id)
            .order_by(Booking.check_in.desc())
            .limit(20)
            .all()
        )
        return {"user": user.full_name, "bookings": [_booking_dict(b) for b in items]}

    return _run(work)


@mcp.tool()
def create_booking(
    room_id: int, check_in: str, check_out: str, guests: int = 1, auth_token: str | None = None
) -> dict:
    """Создаёт бронирование номера room_id на даты (YYYY-MM-DD). Вызывать ТОЛЬКО после того,
    как пользователь явно подтвердил отель, номер, даты и цену."""

    def work(db: Session):
        user = _current_user(db, auth_token)
        data = BookingCreate(
            room_id=room_id,
            check_in=_date(check_in, "check_in"),
            check_out=_date(check_out, "check_out"),
            guests=guests,
        )
        booking = booking_service.create_booking(db, user, data)
        return {"ok": True, "message": "Бронирование создано, ожидает оплаты",
                "booking": _booking_dict(booking)}

    return _run(work)


@mcp.tool()
def cancel_booking(booking_id: int, auth_token: str | None = None) -> dict:
    """Отменяет бронирование пользователя. Вызывать ТОЛЬКО после явного подтверждения."""

    def work(db: Session):
        user = _current_user(db, auth_token)
        booking = db.get(Booking, booking_id)
        if booking is None or booking.user_id != user.id:
            raise ToolError(f"Бронирование {booking_id} не найдено среди ваших")
        booking = booking_service.cancel_booking(db, booking)
        return {"ok": True, "message": "Бронирование отменено", "booking": _booking_dict(booking)}

    return _run(work)


# ------------------------------------------------------------------ авиабилеты


def _flight_dict(f: Flight) -> dict:
    return {
        "flight_id": f.id,
        "flight_number": f.flight_number,
        "airline": f.airline,
        "from": f"{f.from_city} ({f.from_airport})",
        "to": f"{f.to_city} ({f.to_airport})",
        "departure": f.departure_at.strftime("%Y-%m-%d %H:%M"),
        "arrival": f.arrival_at.strftime("%Y-%m-%d %H:%M"),
        "duration": f"{f.duration_minutes // 60}ч {f.duration_minutes % 60:02d}м",
        "price_per_passenger": float(f.price),
        "seats_left": f.seats_left,
        "baggage_kg": f.baggage_kg,
    }


def _ticket_dict(b: FlightBooking) -> dict:
    return {
        "ticket_id": b.id,
        "flight": _flight_dict(b.flight),
        "passengers": b.passengers,
        "passenger_names": b.passenger_names,
        "total_price": float(b.total_price),
        "status": b.status,
    }


@mcp.tool()
def list_flight_cities() -> dict:
    """Города, между которыми летают рейсы (авиабилеты)."""
    return _run(lambda db: {"cities": flight_service.flight_cities(db)})


@mcp.tool()
def search_flights(
    from_city: str | None = None,
    to_city: str | None = None,
    date: str | None = None,
    passengers: int = 1,
) -> dict:
    """Поиск авиарейсов. from_city/to_city — города (можно на любом языке), date — день вылета
    YYYY-MM-DD (если не указан — ближайшие рейсы). Возвращает до 8 рейсов с ценой и местами."""

    def work(db: Session):
        day = _date(date, "date") if date else None
        flights = flight_service.search_flights(db, from_city, to_city, day, passengers, limit=8)
        if not flights:
            return {
                "flights": [],
                "available_cities": flight_service.flight_cities(db),
                "hint": "Рейсов нет. Предложи другую дату (без date — ближайшие рейсы) или эти города.",
            }
        return {"flights": [_flight_dict(f) for f in flights]}

    return _run(work)


@mcp.tool()
def my_flight_tickets(auth_token: str | None = None) -> dict:
    """Авиабилеты текущего пользователя (нужен вход в аккаунт)."""

    def work(db: Session):
        user = _current_user(db, auth_token)
        items = (
            db.query(FlightBooking)
            .filter(FlightBooking.user_id == user.id)
            .order_by(FlightBooking.id.desc())
            .limit(20)
            .all()
        )
        return {"user": user.full_name, "tickets": [_ticket_dict(b) for b in items]}

    return _run(work)


@mcp.tool()
def book_flight(
    flight_id: int,
    passengers: int = 1,
    passenger_names: list[str] | None = None,
    auth_token: str | None = None,
) -> dict:
    """Бронирует авиабилет(ы) на рейс flight_id. passenger_names — ФИО пассажиров как в паспорте.
    Вызывать ТОЛЬКО после явного подтверждения пользователем рейса, даты, пассажиров и цены.
    После брони билет ждёт оплаты на странице «Авиабилеты → Мои билеты»."""

    def work(db: Session):
        user = _current_user(db, auth_token)
        data = FlightBookingCreate(
            flight_id=flight_id, passengers=passengers, passenger_names=passenger_names or []
        )
        booking = flight_service.create_flight_booking(db, user, data)
        return {"ok": True, "message": "Билет забронирован, ожидает оплаты", "ticket": _ticket_dict(booking)}

    return _run(work)


@mcp.tool()
def cancel_flight_ticket(ticket_id: int, auth_token: str | None = None) -> dict:
    """Отменяет авиабилет пользователя. Вызывать ТОЛЬКО после явного подтверждения."""

    def work(db: Session):
        user = _current_user(db, auth_token)
        booking = db.get(FlightBooking, ticket_id)
        if booking is None or booking.user_id != user.id:
            raise ToolError(f"Билет {ticket_id} не найден среди ваших")
        booking = flight_service.cancel_flight_booking(db, booking)
        return {"ok": True, "message": "Билет отменён", "ticket": _ticket_dict(booking)}

    return _run(work)
