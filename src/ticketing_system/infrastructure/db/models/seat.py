from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ticketing_system.infrastructure.db.base import Base

if TYPE_CHECKING:
    from ticketing_system.infrastructure.db.models.performance_seat import (
        PerformanceSeat,
    )
    from ticketing_system.infrastructure.db.models.section import Section


class Seat(Base):
    __tablename__ = "seats"
    __table_args__ = (
        UniqueConstraint(
            "section_id",
            "row_label",
            "seat_number",
            name="uq_seats_section_row_number",
        ),
        UniqueConstraint(
            "section_id",
            "display_code",
            name="uq_seats_section_display_code",
        ),
        CheckConstraint(
            "seat_number > 0",
            name="ck_seats_seat_number_positive",
        ),
        CheckConstraint(
            "display_order > 0",
            name="ck_seats_display_order_positive",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    section_id: Mapped[UUID] = mapped_column(
        ForeignKey("sections.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    row_label: Mapped[str] = mapped_column(String(3), nullable=False)
    seat_number: Mapped[int] = mapped_column(Integer, nullable=False)
    display_code: Mapped[str] = mapped_column(String(30), nullable=False)
    layout_x: Mapped[Decimal | None] = mapped_column(
        Numeric(8, 2),
        nullable=True,
    )
    layout_y: Mapped[Decimal | None] = mapped_column(
        Numeric(8, 2),
        nullable=True,
    )
    display_order: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    section: Mapped[Section] = relationship(back_populates="seats")

    performance_seats: Mapped[list[PerformanceSeat]] = relationship(
        back_populates="seat",
    )
