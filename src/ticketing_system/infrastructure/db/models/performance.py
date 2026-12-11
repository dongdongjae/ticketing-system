from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ticketing_system.domain.enums import PerformanceStatus
from ticketing_system.infrastructure.db.base import Base

if TYPE_CHECKING:
    from ticketing_system.infrastructure.db.models.performance_seat import (
        PerformanceSeat,
    )
    from ticketing_system.infrastructure.db.models.reservation import (
        Reservation,
    )
    from ticketing_system.infrastructure.db.models.venue import Venue


class Performance(Base):
    __tablename__ = "performances"
    __table_args__ = (
        CheckConstraint(
            "booking_opens_at < booking_closes_at",
            name="ck_performances_booking_period",
        ),
        CheckConstraint(
            "booking_closes_at <= starts_at",
            name="ck_performances_booking_closes_before_start",
        ),
        CheckConstraint(
            "max_tickets_per_user BETWEEN 1 AND 10",
            name="ck_performances_max_tickets_per_user",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    venue_id: Mapped[UUID] = mapped_column(
        ForeignKey("venues.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    booking_opens_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    booking_closes_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    status: Mapped[PerformanceStatus] = mapped_column(
        Enum(PerformanceStatus, name="performance_status"),
        nullable=False,
        default=PerformanceStatus.DRAFT,
        server_default=PerformanceStatus.DRAFT.value,
    )
    max_tickets_per_user: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=4,
        server_default="4",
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

    venue: Mapped[Venue] = relationship(back_populates="performances")
    performance_seats: Mapped[list[PerformanceSeat]] = relationship(
        back_populates="performance",
    )

    reservations: Mapped[list[Reservation]] = relationship(
        back_populates="performance",
    )

