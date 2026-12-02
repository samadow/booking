"""
Платежи. Это учебная имитация платёжного шлюза:
- card / paypal -> платёж сразу успешный, бронь подтверждается
- cash          -> платёж "ожидает", гость платит при заселении / в аэропорту, бронь подтверждается
Платить можно за бронь отеля (booking_id) или за авиабилет (flight_booking_id).
В реальном проекте здесь был бы Stripe / Payme / Click и webhook.
"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database import get_db
from app.models.booking import Booking
from app.models.enums import BookingStatus, PaymentMethod, PaymentStatus, UserRole
from app.models.flight import FlightBooking
from app.models.payment import Payment
from app.models.user import User
from app.schemas.payment import PaymentCreate, PaymentResponse

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
def create_payment(
    data: PaymentCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if data.flight_booking_id is not None:
        booking = db.get(FlightBooking, data.flight_booking_id)
    else:
        booking = db.get(Booking, data.booking_id)
    if booking is None or booking.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Бронирование не найдено")

    if booking.status != BookingStatus.PENDING:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Это бронирование не ожидает оплаты")

    payment = Payment(
        booking_id=data.booking_id,
        flight_booking_id=data.flight_booking_id,
        user_id=user.id,
        amount=booking.total_price,
        method=data.method.value,
    )

    if data.method == PaymentMethod.CASH:
        payment.status = PaymentStatus.PENDING.value
    else:
        payment.status = PaymentStatus.SUCCEEDED.value
        payment.transaction_id = "TX-" + uuid.uuid4().hex[:16].upper()

    booking.status = BookingStatus.CONFIRMED.value

    db.add(payment)
    db.commit()
    db.refresh(payment)
    return payment


@router.get("/my", response_model=list[PaymentResponse])
def my_payments(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """История оплат."""
    return (
        db.query(Payment)
        .filter(Payment.user_id == user.id)
        .order_by(Payment.id.desc())
        .all()
    )


@router.get("/{payment_id}", response_model=PaymentResponse)
def get_payment(
    payment_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    payment = db.get(Payment, payment_id)
    if payment is None or (payment.user_id != user.id and user.role != UserRole.ADMIN):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Платёж не найден")
    return payment
