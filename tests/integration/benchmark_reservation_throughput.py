from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from ticketing_system.application.performance_service import (
    CreatePerformanceCommand,
    TicketPrices,
    create_performance,
)
from ticketing_system.application.reservation_service import (
    CreateReservationCommand,
    create_reservation,
)
from ticketing_system.domain.enums import (
    PerformanceSeatStatus,
    PerformanceStatus,
    SeatGrade,
)
from ticketing_system.infrastructure.db.models.performance import Performance
from ticketing_system.infrastructure.db.models.performance_seat import (
    PerformanceSeat,
)
from ticketing_system.infrastructure.db.models.reservation import Reservation
from ticketing_system.infrastructure.db.models.reservation_seat import (
    ReservationSeat,
)
from ticketing_system.infrastructure.db.models.seat import Seat
from ticketing_system.infrastructure.db.models.section import Section
from ticketing_system.infrastructure.db.models.user import User
from ticketing_system.infrastructure.db.models.venue import Venue

KST = ZoneInfo("Asia/Seoul")
BOOKING_NOW = datetime(2027, 2, 25, 12, 0, tzinfo=KST)


@dataclass(frozen=True, slots=True)
class BenchmarkFixtureSet:
    run_id: str
    venue_id: UUID
    section_id: UUID
    seat_id: UUID
    user_id: UUID
    performance_id: UUID
    performance_seat_id: UUID


@pytest.fixture
def benchmark_fixture_set(
    engine: Engine,
) -> Iterator[BenchmarkFixtureSet]:
    run_id = uuid4().hex[:8]

    with Session(engine) as session:
        venue = Venue(
            name=f"Benchmark Arena {run_id}",
            timezone="Asia/Seoul",
        )
        session.add(venue)
        session.flush()

        section = Section(
            venue_id=venue.id,
            code="VIP",
            name="VIP석",
            grade=SeatGrade.VIP,
            display_order=1,
        )
        session.add(section)
        session.flush()

        seat = Seat(
            section_id=section.id,
            row_label="A",
            seat_number=1,
            display_code="VIP-A-01",
            display_order=1,
        )
        session.add(seat)
        session.flush()

        user = User(
            email=f"benchmark-{run_id}@example.com",
            password_hash="not-used-in-benchmark",
        )
        session.add(user)
        session.flush()

        performance = create_performance(
            session,
            CreatePerformanceCommand(
                venue_id=venue.id,
                title=f"Benchmark Concert {run_id}",
                starts_at=datetime(
                    2027,
                    3,
                    20,
                    19,
                    0,
                    tzinfo=KST,
                ),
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
            ),
        )
        performance.status = PerformanceStatus.OPEN
        session.flush()

        performance_seat = session.scalar(
            select(PerformanceSeat).where(
                PerformanceSeat.performance_id == performance.id
            )
        )
        assert performance_seat is not None

        fixture_set = BenchmarkFixtureSet(
            run_id=run_id,
            venue_id=venue.id,
            section_id=section.id,
            seat_id=seat.id,
            user_id=user.id,
            performance_id=performance.id,
            performance_seat_id=performance_seat.id,
        )

        session.commit()

    try:
        yield fixture_set
    finally:
        with engine.begin() as connection:
            connection.execute(
                delete(ReservationSeat).where(
                    ReservationSeat.performance_seat_id
                    == fixture_set.performance_seat_id
                )
            )
            connection.execute(
                delete(Reservation).where(
                    Reservation.performance_id
                    == fixture_set.performance_id
                )
            )
            connection.execute(
                delete(PerformanceSeat).where(
                    PerformanceSeat.id
                    == fixture_set.performance_seat_id
                )
            )
            connection.execute(
                delete(Performance).where(
                    Performance.id == fixture_set.performance_id
                )
            )
            connection.execute(
                delete(Seat).where(Seat.id == fixture_set.seat_id)
            )
            connection.execute(
                delete(Section).where(Section.id == fixture_set.section_id)
            )
            connection.execute(
                delete(Venue).where(Venue.id == fixture_set.venue_id)
            )
            connection.execute(
                delete(User).where(User.id == fixture_set.user_id)
            )

            remaining_venue_count = connection.scalar(
                select(func.count())
                .select_from(Venue)
                .where(Venue.id == fixture_set.venue_id)
            )
            remaining_user_count = connection.scalar(
                select(func.count())
                .select_from(User)
                .where(User.id == fixture_set.user_id)
            )

        assert remaining_venue_count == 0
        assert remaining_user_count == 0


def test_benchmark_fixture_supports_single_reservation(
    engine: Engine,
    benchmark_fixture_set: BenchmarkFixtureSet,
) -> None:
    with Session(engine) as session:
        with session.begin():
            reservation = create_reservation(
                session,
                CreateReservationCommand(
                    user_id=benchmark_fixture_set.user_id,
                    performance_id=benchmark_fixture_set.performance_id,
                    performance_seat_ids=[
                        benchmark_fixture_set.performance_seat_id
                    ],
                ),
                now=BOOKING_NOW,
            )

        reservation_id = reservation.id

    with Session(engine) as session:
        persisted_reservation = session.get(
            Reservation,
            reservation_id,
        )
        performance_seat = session.get(
            PerformanceSeat,
            benchmark_fixture_set.performance_seat_id,
        )

    assert persisted_reservation is not None
    assert persisted_reservation.ticket_count == 1
    assert performance_seat is not None
    assert performance_seat.status == PerformanceSeatStatus.SOLD