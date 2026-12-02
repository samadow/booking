from datetime import date, datetime

from pydantic import BaseModel, Field

from app.models.enums import BookingStatus, RoomType


class BookingCreate(BaseModel):
    room_id: int
    check_in: date
    check_out: date
    guests: int = Field(default=1, ge=1, le=20)


class RoomShort(BaseModel):
    id: int
    name: str
    room_type: RoomType
    price_per_night: float
    photos: list[str]

    model_config = {"from_attributes": True}


class HotelShort(BaseModel):
    id: int
    name: str
    city: str
    image_url: str | None

    model_config = {"from_attributes": True}


class BookingResponse(BaseModel):
    id: int
    user_id: int
    room_id: int
    check_in: date
    check_out: date
    guests: int
    nights: int
    total_price: float
    status: BookingStatus
    has_review: bool
    guest_name: str
    created_at: datetime | None = None
    room: RoomShort
    hotel: HotelShort

    model_config = {"from_attributes": True}
