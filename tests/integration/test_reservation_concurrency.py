from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from queue import Queue
from threading import Event, Thread
from uuid import UUID
from zoneinfo import ZoneInfo
from time import monotonic, sleep

import pytest
from sqlalchemy import delete, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from ticketing_system.application.performance_service import (
    CreatePerformanceCommand,
    TicketPrices,
    create_performance,
)
from ticketing_system.application.reservation_service import (
    CreateReservationCommand,
    SeatNotAvailableError,
    create_reservation,
)
from ticketing_system.domain.enums import (
    PerformanceSeatStatus,
    PerformanceStatus,
    ReservationStatus,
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
class ConcurrentReservationData:
    venue_id: UUID
    section_id: UUID
    seat_id: UUID
    performance_id: UUID
    performance_seat_id: UUID
    first_user_id: UUID
    second_user_id: UUID


@pytest.fixture
def concurrent_reservation_data(
    engine: Engine,
) -> Iterator[ConcurrentReservationData]:
    with Session(engine) as session:
        venue = Venue(
            name="Concurrency Test Arena",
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

        first_user = User(
            email="concurrency-first@example.com",
            password_hash="not-used-in-service-test",
        )
        second_user = User(
            email="concurrency-second@example.com",
            password_hash="not-used-in-service-test",
        )
        session.add_all([first_user, second_user])
        session.flush()

        performance = create_performance(
            session,
            CreatePerformanceCommand(
                venue_id=venue.id,
                title="Concurrency Test Concert",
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

        data = ConcurrentReservationData(
            venue_id=venue.id,
            section_id=section.id,
            seat_id=seat.id,
            performance_id=performance.id,
            performance_seat_id=performance_seat.id,
            first_user_id=first_user.id,
            second_user_id=second_user.id,
        )

        session.commit()

    try:
        yield data
    finally:
        with engine.begin() as connection:
            connection.execute(
                delete(ReservationSeat).where(
                    ReservationSeat.performance_seat_id
                    == data.performance_seat_id
                )
            )
            connection.execute(
                delete(Reservation).where(
                    Reservation.performance_id == data.performance_id
                )
            )
            connection.execute(
                delete(PerformanceSeat).where(
                    PerformanceSeat.id == data.performance_seat_id
                )
            )
            connection.execute(
                delete(Performance).where(
                    Performance.id == data.performance_id
                )
            )
            connection.execute(
                delete(Seat).where(Seat.id == data.seat_id)
            )
            connection.execute(
                delete(Section).where(Section.id == data.section_id)
            )
            connection.execute(
                delete(Venue).where(Venue.id == data.venue_id)
            )
            connection.execute(
                delete(User).where(
                    User.id.in_(
                        [
                            data.first_user_id,
                            data.second_user_id,
                        ]
                    )
                )
            )


def wait_until_backend_waits_for_lock(
    engine: Engine,
    backend_pid: int,
    *,
    timeout_seconds: float = 5,
) -> bool:
    deadline = monotonic() + timeout_seconds

    with engine.connect() as connection:
        while monotonic() < deadline:
            wait_event_type = connection.scalar(
                text(
                    """
                    SELECT wait_event_type
                    FROM pg_stat_activity
                    WHERE pid = :backend_pid
                    """
                ),
                {"backend_pid": backend_pid},
            )

            if wait_event_type == "Lock":
                return True

            sleep(0.05)

    return False


def test_only_one_user_can_reserve_same_seat_concurrently(
    engine: Engine,
    concurrent_reservation_data: ConcurrentReservationData,
) -> None:
    first_reservation_ready = Event()
    allow_first_commit = Event()
    second_attempt_started = Event()
    second_backend_pids: Queue[int] = Queue()
    results: Queue[tuple[str, str | BaseException]] = Queue()

    def reserve_first_user() -> None:
        try:
            with Session(engine) as session:
                with session.begin():
                    create_reservation(
                        session,
                        CreateReservationCommand(
                            user_id=(
                                concurrent_reservation_data.first_user_id
                            ),
                            performance_id=(
                                concurrent_reservation_data.performance_id
                            ),
                            performance_seat_ids=[
                                concurrent_reservation_data.performance_seat_id
                            ],
                        ),
                        now=BOOKING_NOW,
                    )

                    # 예약과 행 잠금은 확보했지만 아직 commit하지 않는다.
                    first_reservation_ready.set()

                    if not allow_first_commit.wait(timeout=10):
                        raise TimeoutError(
                            "First reservation was not released."
                        )
        except BaseException as error:
            results.put(("first", error))
        else:
            results.put(("first", "success"))

    def reserve_second_user() -> None:
        try:
            with Session(engine) as session:
                with session.begin():
                    backend_pid = session.scalar(
                        select(func.pg_backend_pid())
                    )
                    assert backend_pid is not None

                    second_backend_pids.put(backend_pid)
                    second_attempt_started.set()

                    create_reservation(
                        session,
                        CreateReservationCommand(
                            user_id=(
                                concurrent_reservation_data.second_user_id
                            ),
                            performance_id=(
                                concurrent_reservation_data.performance_id
                            ),
                            performance_seat_ids=[
                                concurrent_reservation_data.performance_seat_id
                            ],
                        ),
                        now=BOOKING_NOW,
                    )
        except SeatNotAvailableError:
            results.put(("second", "seat-not-available"))
        except BaseException as error:
            results.put(("second", error))
        else:
            results.put(("second", "success"))

    first_thread = Thread(target=reserve_first_user)
    second_thread = Thread(target=reserve_second_user)
    second_thread_started = False

    first_thread.start()

    try:
        assert first_reservation_ready.wait(timeout=5)

        second_thread.start()
        second_thread_started = True

        assert second_attempt_started.wait(timeout=5)

        second_backend_pid = second_backend_pids.get(timeout=5)

        # B가 실제 PostgreSQL 잠금 대기 상태인지 확인한다.
        assert wait_until_backend_waits_for_lock(
            engine,
            second_backend_pid,
        )

        # A의 commit을 허용하면 B는 잠금 해제 후 SOLD 상태를 확인한다.
        allow_first_commit.set()
    finally:
        # assert 실패 상황에도 A를 풀어 주고 스레드를 종료한다.
        allow_first_commit.set()

        first_thread.join(timeout=10)

        if second_thread_started:
            second_thread.join(timeout=10)

    assert not first_thread.is_alive()

    if second_thread_started:
        assert not second_thread.is_alive()

    outcomes = [results.get(timeout=1) for _ in range(2)]

    unexpected_errors = [
        outcome
        for _, outcome in outcomes
        if isinstance(outcome, BaseException)
    ]
    assert unexpected_errors == []

    outcome_by_user = dict(outcomes)

    assert outcome_by_user["first"] == "success"
    assert outcome_by_user["second"] == "seat-not-available"

    with Session(engine) as session:
        confirmed_reservation_seat_count = session.scalar(
            select(func.count())
            .select_from(ReservationSeat)
            .where(
                ReservationSeat.performance_seat_id
                == concurrent_reservation_data.performance_seat_id,
                ReservationSeat.status == ReservationStatus.CONFIRMED,
            )
        )
        performance_seat = session.get(
            PerformanceSeat,
            concurrent_reservation_data.performance_seat_id,
        )

    assert confirmed_reservation_seat_count == 1
    assert performance_seat is not None
    assert performance_seat.status == PerformanceSeatStatus.SOLD
