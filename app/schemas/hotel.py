from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.room import RoomResponse


class HotelCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: str = ""
    city: str = Field(min_length=2, max_length=100)
    address: str = Field(min_length=2, max_length=255)
    stars: int = Field(default=3, ge=1, le=5)
    image_url: str | None = Field(default=None, max_length=500)


class HotelUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = None
    city: str | None = Field(default=None, min_length=2, max_length=100)
    address: str | None = Field(default=None, min_length=2, max_length=255)
    stars: int | None = Field(default=None, ge=1, le=5)
    image_url: str | None = Field(default=None, max_length=500)


class HotelResponse(BaseModel):
    id: int
    owner_id: int
    name: str
    description: str
    city: str
    address: str
    stars: int
    image_url: str | None
    rating: float
    reviews_count: int
    min_price: float | None = None
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class HotelDetail(HotelResponse):
    rooms: list[RoomResponse] = []


class HotelSearchResult(HotelResponse):
    available_rooms: int = 0
