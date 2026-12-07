from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import DateTime, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ticketing_system.infrastructure.db.base import Base

if TYPE_CHECKING:
    from ticketing_system.infrastructure.db.models.performance import (
        Performance,
    )
    from ticketing_system.infrastructure.db.models.section import Section


class Venue(Base):
    __tablename__ = "venues"

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    timezone: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="Asia/Seoul",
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

    sections: Mapped[list[Section]] = relationship(
        back_populates="venue",
    )

    performances: Mapped[list[Performance]] = relationship(
        back_populates="venue",
    )
