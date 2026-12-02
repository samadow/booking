from datetime import datetime

from pydantic import BaseModel, model_validator

from app.models.enums import PaymentMethod, PaymentStatus


class PaymentCreate(BaseModel):
    """Нужно указать ОДНО: booking_id (отель) или flight_booking_id (авиабилет)."""

    booking_id: int | None = None
    flight_booking_id: int | None = None
    method: PaymentMethod = PaymentMethod.CARD

    @model_validator(mode="after")
    def exactly_one_target(self):
        if (self.booking_id is None) == (self.flight_booking_id is None):
            raise ValueError("Укажите booking_id или flight_booking_id")
        return self


class PaymentResponse(BaseModel):
    id: int
    booking_id: int | None
    flight_booking_id: int | None = None
    user_id: int
    amount: float
    method: PaymentMethod
    status: PaymentStatus
    transaction_id: str | None
    created_at: datetime | None = None

    model_config = {"from_attributes": True}
