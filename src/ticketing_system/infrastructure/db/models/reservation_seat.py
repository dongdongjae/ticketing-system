from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ticketing_system.domain.enums import ReservationStatus
from ticketing_system.infrastructure.db.base import Base

if TYPE_CHECKING:
    from ticketing_system.infrastructure.db.models.performance_seat import (
        PerformanceSeat,
    )
    from ticketing_system.infrastructure.db.models.reservation import (
        Reservation,
    )


class ReservationSeat(Base):
    __tablename__ = "reservation_seats"
    __table_args__ = (
        CheckConstraint(
            "price >= 0",
            name="ck_reservation_seats_price_non_negative",
        ),
        Index(
            "uq_reservation_seats_confirmed_performance_seat",
            "performance_seat_id",
            unique=True,
            postgresql_where=text("status = 'CONFIRMED'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    reservation_id: Mapped[UUID] = mapped_column(
        ForeignKey("reservations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    performance_seat_id: Mapped[UUID] = mapped_column(
        ForeignKey("performance_seats.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    price: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    status: Mapped[ReservationStatus] = mapped_column(
        Enum(ReservationStatus, name="reservation_status"),
        nullable=False,
        default=ReservationStatus.CONFIRMED,
        server_default=ReservationStatus.CONFIRMED.value,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    reservation: Mapped[Reservation] = relationship(
        back_populates="reservation_seats",
    )
    performance_seat: Mapped[PerformanceSeat] = relationship(
        back_populates="reservation_seats",
    )
