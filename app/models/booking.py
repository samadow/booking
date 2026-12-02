from sqlalchemy import Column, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, func
from sqlalchemy.orm import relationship

from app.database import Base
from app.models.enums import BookingStatus


class Booking(Base):
    __tablename__ = "bookings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    room_id = Column(Integer, ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False)
    check_in = Column(Date, nullable=False)
    check_out = Column(Date, nullable=False)
    guests = Column(Integer, nullable=False, default=1)
    total_price = Column(Numeric(10, 2), nullable=False)
    status = Column(String(20), nullable=False, default=BookingStatus.PENDING.value)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="bookings")
    room = relationship("Room", back_populates="bookings")
    payments = relationship("Payment", back_populates="booking", cascade="all, delete-orphan")
    review = relationship("Review", back_populates="booking", uselist=False, cascade="all, delete-orphan")

    # Индекс ускоряет проверку пересечения дат
    __table_args__ = (Index("ix_bookings_room_dates", "room_id", "check_in", "check_out"),)

    # ---- удобные свойства для ответа API ----
    @property
    def nights(self) -> int:
        return (self.check_out - self.check_in).days

    @property
    def hotel(self):
        return self.room.hotel if self.room else None

    @property
    def has_review(self) -> bool:
        return self.review is not None

    @property
    def guest_name(self) -> str:
        return self.user.full_name if self.user else ""
