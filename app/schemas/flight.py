from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.enums import BookingStatus


class FlightBase(BaseModel):
    flight_number: str = Field(min_length=2, max_length=10)
    airline: str = Field(min_length=2, max_length=100)
    from_city: str = Field(min_length=2, max_length=100)
    from_airport: str = Field(min_length=3, max_length=3)
    to_city: str = Field(min_length=2, max_length=100)
    to_airport: str = Field(min_length=3, max_length=3)
    departure_at: datetime
    arrival_at: datetime
    price: float = Field(gt=0, le=100_000)
    seats_total: int = Field(default=150, ge=1, le=900)
    baggage_kg: int = Field(default=20, ge=0, le=50)

    @field_validator("from_airport", "to_airport")
    @classmethod
    def upper_code(cls, v: str) -> str:
        return v.strip().upper()


class FlightCreate(FlightBase):
    @model_validator(mode="after")
    def check(self):
        if self.arrival_at <= self.departure_at:
            raise ValueError("Время прилёта должно быть позже вылета")
        if self.from_city.strip().lower() == self.to_city.strip().lower():
            raise ValueError("Город вылета и прилёта совпадают")
        return self


class FlightUpdate(BaseModel):
    """Админ может поменять любое поле."""

    flight_number: str | None = Field(default=None, min_length=2, max_length=10)
    airline: str | None = Field(default=None, min_length=2, max_length=100)
    departure_at: datetime | None = None
    arrival_at: datetime | None = None
    price: float | None = Field(default=None, gt=0, le=100_000)
    seats_total: int | None = Field(default=None, ge=1, le=900)
    baggage_kg: int | None = Field(default=None, ge=0, le=50)


class FlightResponse(FlightBase):
    id: int
    seats_left: int
    duration_minutes: int

    model_config = {"from_attributes": True}


class FlightBookingCreate(BaseModel):
    flight_id: int
    passengers: int = Field(default=1, ge=1, le=9)
    # Имена пассажиров как в паспорте. Можно не указывать — подставим имя покупателя
    passenger_names: list[str] = Field(default_factory=list, max_length=9)

    @field_validator("passenger_names")
    @classmethod
    def clean_names(cls, names: list[str]) -> list[str]:
        names = [n.strip() for n in names if n and n.strip()]
        for n in names:
            if len(n) > 100:
                raise ValueError("Имя пассажира слишком длинное")
        return names


class FlightBookingResponse(BaseModel):
    id: int
    user_id: int
    flight_id: int
    passengers: int
    passenger_names: list[str]
    total_price: float
    status: BookingStatus
    guest_name: str
    created_at: datetime | None = None
    flight: FlightResponse

    model_config = {"from_attributes": True}
