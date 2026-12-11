from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from ticketing_system.application.performance_service import (
    CreatePerformanceCommand,
    TicketPrices,
    create_performance,
)
from ticketing_system.application.reservation_service import (
    CreateReservationCommand,
    InvalidSeatSelectionError,
    PerformanceNotBookableError,
    SeatNotAvailableError,
    TicketLimitExceededError,
    create_reservation,
)
from ticketing_system.domain.enums import (
    PerformanceSeatStatus,
    PerformanceStatus,
)
from ticketing_system.infrastructure.db.models.performance_seat import (
    PerformanceSeat,
)
from ticketing_system.infrastructure.db.models.reservation_seat import (
    ReservationSeat,
)
from ticketing_system.infrastructure.db.models.user import User
from ticketing_system.infrastructure.db.models.venue import Venue

KST = ZoneInfo("Asia/Seoul")
BOOKING_NOW = datetime(2027, 2, 25, 12, 0, tzinfo=KST)


def create_user(session: Session) -> User:
    user = User(
        email="reservation-user@example.com",
        password_hash="not-used-in-service-test",
    )
    session.add(user)
    session.flush()

    return user


def create_open_performance(
    session: Session,
    venue: Venue,
):
    performance = create_performance(
        session,
        CreatePerformanceCommand(
            venue_id=venue.id,
            title="Reservation Test Concert",
            starts_at=datetime(2027, 3, 20, 19, 0, tzinfo=KST),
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

    return performance


def get_performance_seats(
    session: Session,
    performance_id,
    count: int,
) -> list[PerformanceSeat]:
    return list(
        session.scalars(
            select(PerformanceSeat)
            .where(PerformanceSeat.performance_id == performance_id)
            .order_by(PerformanceSeat.id)
            .limit(count)
        )
    )


def test_create_reservation_marks_seats_as_sold(
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    user = create_user(session)
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    seats = get_performance_seats(session, performance.id, count=2)

    reservation = create_reservation(
        session,
        CreateReservationCommand(
            user_id=user.id,
            performance_id=performance.id,
            performance_seat_ids=[seat.id for seat in seats],
        ),
        now=BOOKING_NOW,
    )

    reservation_seats = list(
        session.scalars(
            select(ReservationSeat).where(
                ReservationSeat.reservation_id == reservation.id
            )
        )
    )

    assert reservation.ticket_count == 2
    assert reservation.total_amount == sum(seat.price for seat in seats)
    assert len(reservation_seats) == 2
    assert {seat.status for seat in seats} == {
        PerformanceSeatStatus.SOLD,
    }


def test_create_reservation_rejects_sold_seat(
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    user = create_user(session)
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    seat = get_performance_seats(session, performance.id, count=1)[0]

    command = CreateReservationCommand(
        user_id=user.id,
        performance_id=performance.id,
        performance_seat_ids=[seat.id],
    )

    create_reservation(session, command, now=BOOKING_NOW)

    with pytest.raises(SeatNotAvailableError):
        create_reservation(session, command, now=BOOKING_NOW)


def test_create_reservation_rejects_more_than_ticket_limit(
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    user = create_user(session)
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    seats = get_performance_seats(session, performance.id, count=5)

    with pytest.raises(TicketLimitExceededError):
        create_reservation(
            session,
            CreateReservationCommand(
                user_id=user.id,
                performance_id=performance.id,
                performance_seat_ids=[seat.id for seat in seats],
            ),
            now=BOOKING_NOW,
        )


def test_create_reservation_rejects_when_total_exceeds_limit(
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    user = create_user(session)
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    seats = get_performance_seats(session, performance.id, count=5)

    create_reservation(
        session,
        CreateReservationCommand(
            user_id=user.id,
            performance_id=performance.id,
            performance_seat_ids=[seat.id for seat in seats[:3]],
        ),
        now=BOOKING_NOW,
    )

    with pytest.raises(TicketLimitExceededError):
        create_reservation(
            session,
            CreateReservationCommand(
                user_id=user.id,
                performance_id=performance.id,
                performance_seat_ids=[seat.id for seat in seats[3:]],
            ),
            now=BOOKING_NOW,
        )


def test_create_reservation_rejects_draft_performance(
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    user = create_user(session)
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    performance.status = PerformanceStatus.DRAFT
    seat = get_performance_seats(session, performance.id, count=1)[0]

    with pytest.raises(PerformanceNotBookableError):
        create_reservation(
            session,
            CreateReservationCommand(
                user_id=user.id,
                performance_id=performance.id,
                performance_seat_ids=[seat.id],
            ),
            now=BOOKING_NOW,
        )


@pytest.mark.parametrize(
    "now",
    [
        datetime(2027, 2, 20, 13, 59, tzinfo=KST),
        datetime(2027, 3, 20, 18, 0, tzinfo=KST),
    ],
)
def test_create_reservation_rejects_outside_booking_period(
    session: Session,
    venue_with_2000_seats: Venue,
    now: datetime,
) -> None:
    user = create_user(session)
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    seat = get_performance_seats(session, performance.id, count=1)[0]

    with pytest.raises(PerformanceNotBookableError):
        create_reservation(
            session,
            CreateReservationCommand(
                user_id=user.id,
                performance_id=performance.id,
                performance_seat_ids=[seat.id],
            ),
            now=now,
        )


def test_create_reservation_rejects_seat_from_another_performance(
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    user = create_user(session)
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    other_performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    other_seat = get_performance_seats(
        session,
        other_performance.id,
        count=1,
    )[0]

    with pytest.raises(InvalidSeatSelectionError):
        create_reservation(
            session,
            CreateReservationCommand(
                user_id=user.id,
                performance_id=performance.id,
                performance_seat_ids=[other_seat.id],
            ),
            now=BOOKING_NOW,
        )


def test_create_reservation_rejects_duplicate_seat_id(
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    user = create_user(session)
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    seat = get_performance_seats(session, performance.id, count=1)[0]

    with pytest.raises(InvalidSeatSelectionError):
        CreateReservationCommand(
            user_id=user.id,
            performance_id=performance.id,
            performance_seat_ids=[seat.id, seat.id],
        )
