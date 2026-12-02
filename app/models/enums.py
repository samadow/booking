"""
Все возможные значения статусов и типов.
В базе хранятся как обычные строки, например "customer" или "pending".
"""
from enum import StrEnum


class UserRole(StrEnum):
    CUSTOMER = "customer"
    HOTEL_OWNER = "hotel_owner"
    ADMIN = "admin"


class RoomType(StrEnum):
    SINGLE = "single"
    DOUBLE = "double"
    TWIN = "twin"
    SUITE = "suite"
    FAMILY = "family"
    DELUXE = "deluxe"


class BookingStatus(StrEnum):
    PENDING = "pending"        # создано, ждёт оплаты
    CONFIRMED = "confirmed"    # оплачено / подтверждено
    CANCELLED = "cancelled"    # отменено
    COMPLETED = "completed"    # гость выехал


class PaymentMethod(StrEnum):
    CARD = "card"
    PAYPAL = "paypal"
    CASH = "cash"              # оплата при заселении


class PaymentStatus(StrEnum):
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    REFUNDED = "refunded"
