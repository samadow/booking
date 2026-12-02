"""flights and flight bookings

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-21 10:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, Sequence[str], None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "flights",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("flight_number", sa.String(length=10), nullable=False),
        sa.Column("airline", sa.String(length=100), nullable=False),
        sa.Column("from_city", sa.String(length=100), nullable=False),
        sa.Column("from_airport", sa.String(length=3), nullable=False),
        sa.Column("to_city", sa.String(length=100), nullable=False),
        sa.Column("to_airport", sa.String(length=3), nullable=False),
        sa.Column("departure_at", sa.DateTime(), nullable=False),
        sa.Column("arrival_at", sa.DateTime(), nullable=False),
        sa.Column("price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("seats_total", sa.Integer(), nullable=False),
        sa.Column("baggage_kg", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("flights") as batch_op:
        batch_op.create_index("ix_flights_id", ["id"])
        batch_op.create_index("ix_flights_from_city", ["from_city"])
        batch_op.create_index("ix_flights_to_city", ["to_city"])
        batch_op.create_index("ix_flights_departure_at", ["departure_at"])

    op.create_table(
        "flight_bookings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("flight_id", sa.Integer(), nullable=False),
        sa.Column("passengers", sa.Integer(), nullable=False),
        sa.Column("passenger_names", sa.JSON(), nullable=False),
        sa.Column("total_price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=True),
        sa.ForeignKeyConstraint(["flight_id"], ["flights.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("flight_bookings") as batch_op:
        batch_op.create_index("ix_flight_bookings_id", ["id"])
        batch_op.create_index("ix_flight_bookings_user_id", ["user_id"])
        batch_op.create_index("ix_flight_bookings_flight_id", ["flight_id"])

    # Платёж теперь может быть за отель ИЛИ за авиабилет
    with op.batch_alter_table("payments") as batch_op:
        batch_op.alter_column("booking_id", existing_type=sa.Integer(), nullable=True)
        batch_op.add_column(sa.Column("flight_booking_id", sa.Integer(), nullable=True))
        batch_op.create_index("ix_payments_flight_booking_id", ["flight_booking_id"])
        batch_op.create_foreign_key(
            "fk_payments_flight_booking_id", "flight_bookings",
            ["flight_booking_id"], ["id"], ondelete="CASCADE",
        )


def downgrade() -> None:
    with op.batch_alter_table("payments") as batch_op:
        batch_op.drop_constraint("fk_payments_flight_booking_id", type_="foreignkey")
        batch_op.drop_index("ix_payments_flight_booking_id")
        batch_op.drop_column("flight_booking_id")
        batch_op.alter_column("booking_id", existing_type=sa.Integer(), nullable=False)
    op.drop_table("flight_bookings")
    op.drop_table("flights")
