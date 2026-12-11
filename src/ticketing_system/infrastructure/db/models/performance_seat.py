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
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ticketing_system.domain.enums import PerformanceSeatStatus
from ticketing_system.infrastructure.db.base import Base

if TYPE_CHECKING:
    from ticketing_system.infrastructure.db.models.performance import Performance
    from ticketing_system.infrastructure.db.models.reservation_seat import (
        ReservationSeat,
    )
    from ticketing_system.infrastructure.db.models.seat import Seat


class PerformanceSeat(Base):
    __tablename__ = "performance_seats"
    __table_args__ = (
        UniqueConstraint(
            "performance_id",
            "seat_id",
            name="uq_performance_seats_performance_id_seat_id",
        ),
        CheckConstraint(
            "price >= 0",
            name="ck_performance_seats_price_non_negative",
        ),
        Index(
            "ix_performance_seats_performance_id_status",
            "performance_id",
            "status",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    performance_id: Mapped[UUID] = mapped_column(
        ForeignKey("performances.id", ondelete="RESTRICT"),
        nullable=False,
    )
    seat_id: Mapped[UUID] = mapped_column(
        ForeignKey("seats.id", ondelete="RESTRICT"),
        nullable=False,
    )
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[PerformanceSeatStatus] = mapped_column(
        Enum(
            PerformanceSeatStatus,
            name="performance_seat_status",
        ),
        nullable=False,
        default=PerformanceSeatStatus.AVAILABLE,
        server_default=PerformanceSeatStatus.AVAILABLE.value,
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

    performance: Mapped[Performance] = relationship(
        back_populates="performance_seats",
    )
    seat: Mapped[Seat] = relationship(
        back_populates="performance_seats",
    )
    reservation_seats: Mapped[list[ReservationSeat]] = relationship(
        back_populates="performance_seat",
    )
