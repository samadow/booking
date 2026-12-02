from datetime import datetime
from pydantic import BaseModel, Field


class ReviewCreate(BaseModel):
    booking_id: int
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=2000)


class ReviewResponse(BaseModel):
    id: int
    hotel_id: int
    booking_id: int
    user_id: int
    user_name: str
    rating: int
    comment: str
    created_at: datetime | None = None

    model_config = {"from_attributes": True}
