from pydantic import BaseModel, Field

from app.models.enums import RoomType


class RoomCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    room_type: RoomType = RoomType.DOUBLE
    price_per_night: float = Field(gt=0, le=100000)
    capacity: int = Field(ge=1, le=20)
    description: str = ""
    amenities: list[str] = []
    photos: list[str] = []


class RoomUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    room_type: RoomType | None = None
    price_per_night: float | None = Field(default=None, gt=0, le=100000)
    capacity: int | None = Field(default=None, ge=1, le=20)
    description: str | None = None
    amenities: list[str] | None = None
    photos: list[str] | None = None


class RoomResponse(BaseModel):
    id: int
    hotel_id: int
    name: str
    room_type: RoomType
    price_per_night: float
    capacity: int
    description: str
    amenities: list[str]
    photos: list[str]

    model_config = {"from_attributes": True}
