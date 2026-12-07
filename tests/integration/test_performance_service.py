from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ticketing_system.application.performance_service import (
    CreatePerformanceCommand,
    TicketPrices,
    VenueNotFoundError,
    create_performance,
)
from ticketing_system.domain.enums import (
    PerformanceSeatStatus,
    PerformanceStatus,
    SeatGrade,
)
from ticketing_system.domain.seat_layout import (
    DEFAULT_SECTION_LAYOUTS,
    build_default_seat_layout,
)
from ticketing_system.infrastructure.db.models.performance import Performance
from ticketing_system.infrastructure.db.models.performance_seat import (
    PerformanceSeat,
)
from ticketing_system.infrastructure.db.models.seat import Seat
from ticketing_system.infrastructure.db.models.section import Section
from ticketing_system.infrastructure.db.models.venue import Venue

KST = ZoneInfo("Asia/Seoul")


@pytest.fixture
def venue_with_2000_seats(session: Session) -> Venue:
    venue = Venue(
        name="Test Arena",
        timezone="Asia/Seoul",
    )
    session.add(venue)
    session.flush()

    sections_by_code: dict[str, Section] = {}

    for layout in DEFAULT_SECTION_LAYOUTS:
        section = Section(
            venue_id=venue.id,
            code=layout.code,
            name=layout.name,
            grade=layout.grade,
            display_order=layout.display_order,
        )
        session.add(section)
        sections_by_code[layout.code] = section

    session.flush()

    session.add_all(
        [
            Seat(
                section_id=sections_by_code[seat.section_code].id,
                row_label=seat.row_label,
                seat_number=seat.seat_number,
                display_code=seat.display_code,
                display_order=seat.display_order,
            )
            for seat in build_default_seat_layout()
        ]
    )
    session.flush()

    return venue


def create_command(
    venue_id,
    *,
    title: str = "Test Concert",
    starts_at: datetime | None = None,
) -> CreatePerformanceCommand:
    starts_at = starts_at or datetime(
        2027,
        3,
        20,
        19,
        0,
        tzinfo=KST,
    )

    return CreatePerformanceCommand(
        venue_id=venue_id,
        title=title,
        starts_at=starts_at,
        booking_opens_at=datetime(
            2027,
            2,
            20,
            14,
            0,
            tzinfo=KST,
        ),
        booking_closes_at=datetime(
            2027,
            3,
            20,
            18,
            0,
            tzinfo=KST,
        ),
        prices=TicketPrices(
            vip=198_000,
            r=143_000,
            s=99_000,
        ),
    )


def test_create_performance_copies_2000_seats(
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_performance(
        session,
        create_command(venue_with_2000_seats.id),
    )

    performance_seat_count = session.scalar(
        select(func.count())
        .select_from(PerformanceSeat)
        .where(PerformanceSeat.performance_id == performance.id)
    )

    assert performance.status == PerformanceStatus.DRAFT
    assert performance_seat_count == 2000


def test_create_performance_applies_prices_by_grade(
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_performance(
        session,
        create_command(venue_with_2000_seats.id),
    )

    price_by_grade = dict(
        session.execute(
            select(
                Section.grade,
                PerformanceSeat.price,
            )
            .join(Seat, Seat.section_id == Section.id)
            .join(
                PerformanceSeat,
                PerformanceSeat.seat_id == Seat.id,
            )
            .where(PerformanceSeat.performance_id == performance.id)
            .distinct()
        ).all()
    )

    assert price_by_grade == {
        SeatGrade.VIP: 198_000,
        SeatGrade.R: 143_000,
        SeatGrade.S: 99_000,
    }


def test_created_performance_seats_are_available(
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_performance(
        session,
        create_command(venue_with_2000_seats.id),
    )

    statuses = set(
        session.scalars(
            select(PerformanceSeat.status)
            .where(PerformanceSeat.performance_id == performance.id)
        )
    )

    assert statuses == {PerformanceSeatStatus.AVAILABLE}


def test_performances_have_independent_inventory(
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    first = create_performance(
        session,
        create_command(
            venue_with_2000_seats.id,
            title="First Concert",
        ),
    )
    second = create_performance(
        session,
        create_command(
            venue_with_2000_seats.id,
            title="Second Concert",
            starts_at=datetime(
                2027,
                3,
                21,
                19,
                0,
                tzinfo=KST,
            ),
        ),
    )

    first_seat_ids = set(
        session.scalars(
            select(PerformanceSeat.id)
            .where(PerformanceSeat.performance_id == first.id)
        )
    )
    second_seat_ids = set(
        session.scalars(
            select(PerformanceSeat.id)
            .where(PerformanceSeat.performance_id == second.id)
        )
    )

    assert len(first_seat_ids) == 2000
    assert len(second_seat_ids) == 2000
    assert first_seat_ids.isdisjoint(second_seat_ids)


def test_create_performance_fails_for_unknown_venue(
    session: Session,
) -> None:
    with pytest.raises(VenueNotFoundError):
        create_performance(
            session,
            create_command(uuid4()),
        )

    performance_count = session.scalar(
        select(func.count()).select_from(Performance)
    )

    assert performance_count == 0