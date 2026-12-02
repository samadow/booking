from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import relationship

from app.database import Base


class Hotel(Base):
    __tablename__ = "hotels"

    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(150), nullable=False)
    description = Column(Text, nullable=False, default="")
    city = Column(String(100), nullable=False, index=True)
    address = Column(String(255), nullable=False)
    stars = Column(Integer, nullable=False, default=3)
    image_url = Column(String(500), nullable=True)

    # Средний рейтинг пересчитывается при каждом новом отзыве
    rating = Column(Float, nullable=False, default=0)
    reviews_count = Column(Integer, nullable=False, default=0)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    owner = relationship("User", back_populates="hotels")
    rooms = relationship("Room", back_populates="hotel", cascade="all, delete-orphan")
    reviews = relationship("Review", back_populates="hotel", cascade="all, delete-orphan")

    @property
    def min_price(self):
        """Самая низкая цена за ночь среди номеров отеля."""
        prices = [room.price_per_night for room in self.rooms]
        return min(prices) if prices else None
