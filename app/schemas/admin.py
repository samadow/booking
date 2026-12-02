from pydantic import BaseModel

from app.models.enums import BookingStatus, UserRole


class AdminUserUpdate(BaseModel):
    role: UserRole | None = None
    is_active: bool | None = None


class AdminBookingUpdate(BaseModel):
    status: BookingStatus


class TopHotel(BaseModel):
    id: int
    name: str
    city: str
    bookings: int


class StatsResponse(BaseModel):
    users_total: int
    users_by_role: dict[str, int]
    hotels_total: int
    rooms_total: int
    bookings_total: int
    bookings_by_status: dict[str, int]
    revenue_total: float
    reviews_total: int
    average_rating: float
    flights_total: int = 0
    flight_bookings_total: int = 0
    top_hotels: list[TopHotel]
