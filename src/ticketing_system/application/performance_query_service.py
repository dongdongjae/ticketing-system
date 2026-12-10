from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ticketing_system.domain.enums import (
    PerformanceSeatStatus,
    PerformanceStatus,
    SeatGrade,
)
from ticketing_system.infrastructure.db.models.performance import Performance
from ticketing_system.infrastructure.db.models.performance_seat import (
    PerformanceSeat,
)
from ticketing_system.infrastructure.db.models.seat import Seat
from ticketing_system.infrastructure.db.models.section import Section
from ticketing_system.infrastructure.db.models.venue import Venue


class PerformanceNotFoundError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class PerformanceView:
    id: UUID
    title: str
    venue_name: str
    starts_at: datetime
    booking_opens_at: datetime
    booking_closes_at: datetime
    status: PerformanceStatus
    remaining_seat_count: int


@dataclass(frozen=True, slots=True)
class PerformanceSeatView:
    id: UUID
    section_code: str
    section_name: str
    grade: SeatGrade
    row_label: str
    seat_number: int
    display_code: str
    price: int
    status: PerformanceSeatStatus


def _performance_statement():
    available_seat_count = func.count(PerformanceSeat.id).filter(
        PerformanceSeat.status == PerformanceSeatStatus.AVAILABLE
    )

    return (
        select(
            Performance,
            Venue.name,
            available_seat_count.label("remaining_seat_count"),
        )
        .join(Venue, Venue.id == Performance.venue_id)
        .outerjoin(
            PerformanceSeat,
            PerformanceSeat.performance_id == Performance.id,
        )
        .where(Performance.status == PerformanceStatus.OPEN)
        .group_by(Performance.id, Venue.name)
    )


def _to_performance_view(
    performance: Performance,
    venue_name: str,
    remaining_seat_count: int,
) -> PerformanceView:
    return PerformanceView(
        id=performance.id,
        title=performance.title,
        venue_name=venue_name,
        starts_at=performance.starts_at,
        booking_opens_at=performance.booking_opens_at,
        booking_closes_at=performance.booking_closes_at,
        status=performance.status,
        remaining_seat_count=remaining_seat_count,
    )


def list_open_performances(
    session: Session,
) -> list[PerformanceView]:
    statement = _performance_statement().order_by(Performance.starts_at)

    return [
        _to_performance_view(
            performance,
            venue_name,
            remaining_seat_count,
        )
        for performance, venue_name, remaining_seat_count in session.execute(
            statement
        ).all()
    ]


def get_open_performance(
    session: Session,
    performance_id: UUID,
) -> PerformanceView:
    statement = _performance_statement().where(Performance.id == performance_id)

    row = session.execute(statement).one_or_none()

    if row is None:
        raise PerformanceNotFoundError(f"Performance not found: {performance_id}")

    performance, venue_name, remaining_seat_count = row

    return _to_performance_view(
        performance,
        venue_name,
        remaining_seat_count,
    )


def get_open_performance_seats(
    session: Session,
    performance_id: UUID,
) -> list[PerformanceSeatView]:
    get_open_performance(session, performance_id)

    statement = (
        select(
            PerformanceSeat,
            Seat,
            Section,
        )
        .join(Seat, Seat.id == PerformanceSeat.seat_id)
        .join(Section, Section.id == Seat.section_id)
        .where(PerformanceSeat.performance_id == performance_id)
        .order_by(
            Section.display_order,
            Seat.display_order,
        )
    )

    return [
        PerformanceSeatView(
            id=performance_seat.id,
            section_code=section.code,
            section_name=section.name,
            grade=section.grade,
            row_label=seat.row_label,
            seat_number=seat.seat_number,
            display_code=seat.display_code,
            price=performance_seat.price,
            status=performance_seat.status,
        )
        for performance_seat, seat, section in session.execute(statement).all()
    ]
