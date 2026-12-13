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
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ticketing_system.domain.enums import ReservationStatus
from ticketing_system.infrastructure.db.base import Base

if TYPE_CHECKING:
    from ticketing_system.infrastructure.db.models.performance import (
        Performance,
    )
    from ticketing_system.infrastructure.db.models.reservation_seat import (
        ReservationSeat,
    )
    from ticketing_system.infrastructure.db.models.user import User


class Reservation(Base):
    __tablename__ = "reservations"
    __table_args__ = (
        CheckConstraint(
            "ticket_count BETWEEN 1 AND 10",
            name="ck_reservations_ticket_count",
        ),
        CheckConstraint(
            "total_amount >= 0",
            name="ck_reservations_total_amount_non_negative",
        ),
        Index(
            "ix_reservations_user_id_status",
            "user_id",
            "status",
        ),
        Index(
            "ix_reservations_performance_id_status",
            "performance_id",
            "status",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    performance_id: Mapped[UUID] = mapped_column(
        ForeignKey("performances.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[ReservationStatus] = mapped_column(
        Enum(ReservationStatus, name="reservation_status"),
        nullable=False,
        default=ReservationStatus.CONFIRMED,
        server_default=ReservationStatus.CONFIRMED.value,
    )
    ticket_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    total_amount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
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

    user: Mapped[User] = relationship(back_populates="reservations")
    performance: Mapped[Performance] = relationship(
        back_populates="reservations",
    )
    reservation_seats: Mapped[list[ReservationSeat]] = relationship(
        back_populates="reservation",
    )
