from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ticketing_system.domain.enums import (
    PerformanceSeatStatus,
    PerformanceStatus,
    ReservationStatus,
)
from ticketing_system.infrastructure.db.models.performance import Performance
from ticketing_system.infrastructure.db.models.performance_seat import (
    PerformanceSeat,
)
from ticketing_system.infrastructure.db.models.reservation import Reservation
from ticketing_system.infrastructure.db.models.reservation_seat import (
    ReservationSeat,
)
from ticketing_system.infrastructure.db.models.user import User


class UserNotFoundError(Exception):
    pass


class PerformanceNotFoundError(Exception):
    pass


class PerformanceNotBookableError(Exception):
    pass


class InvalidSeatSelectionError(Exception):
    pass


class SeatNotAvailableError(Exception):
    pass


class TicketLimitExceededError(Exception):
    pass


class ReservationNotFoundError(Exception):
    pass


class ReservationNotCancellableError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class CreateReservationCommand:
    user_id: UUID
    performance_id: UUID
    performance_seat_ids: Sequence[UUID]

    def __post_init__(self) -> None:
        if not self.performance_seat_ids:
            raise InvalidSeatSelectionError

        if len(set(self.performance_seat_ids)) != len(self.performance_seat_ids):
            raise InvalidSeatSelectionError


def create_reservation(
    session: Session,
    command: CreateReservationCommand,
    *,
    now: datetime,
) -> Reservation:
    # 같은 사용자의 동시 예약을 직렬화
    user = session.scalar(
        select(User).where(User.id == command.user_id).with_for_update()
    )
    if user is None:
        raise UserNotFoundError

    performance = session.scalar(
        select(Performance)
        .where(Performance.id == command.performance_id)
        .with_for_update()
    )
    if performance is None:
        raise PerformanceNotFoundError

    if performance.status != PerformanceStatus.OPEN:
        raise PerformanceNotBookableError

    if not (performance.booking_opens_at <= now < performance.booking_closes_at):
        raise PerformanceNotBookableError

    requested_seat_count = len(command.performance_seat_ids)

    if requested_seat_count > performance.max_tickets_per_user:
        raise TicketLimitExceededError

    performance_seats = session.scalars(
        select(PerformanceSeat)
        .where(
            PerformanceSeat.performance_id == performance.id,
            PerformanceSeat.id.in_(command.performance_seat_ids),
        )
        .order_by(PerformanceSeat.id)
        .with_for_update()
    ).all()

    if len(performance_seats) != requested_seat_count:
        raise InvalidSeatSelectionError

    if any(
        seat.status != PerformanceSeatStatus.AVAILABLE for seat in performance_seats
    ):
        raise SeatNotAvailableError

    confirmed_ticket_count = session.scalar(
        select(
            func.coalesce(
                func.sum(Reservation.ticket_count),
                0,
            )
        ).where(
            Reservation.user_id == user.id,
            Reservation.performance_id == performance.id,
            Reservation.status == ReservationStatus.CONFIRMED,
        )
    )

    # 이전 예약 + 현재 예약
    if confirmed_ticket_count + requested_seat_count > performance.max_tickets_per_user:
        raise TicketLimitExceededError

    reservation = Reservation(
        user_id=user.id,
        performance_id=performance.id,
        ticket_count=requested_seat_count,
        total_amount=sum(seat.price for seat in performance_seats),
    )
    session.add(reservation)
    session.flush()

    session.add_all(
        [
            ReservationSeat(
                reservation_id=reservation.id,
                performance_seat_id=seat.id,
                price=seat.price,
            )
            for seat in performance_seats
        ]
    )

    for seat in performance_seats:
        seat.status = PerformanceSeatStatus.SOLD

    session.flush()

    return reservation


def cancel_reservation(
    session: Session,
    *,
    reservation_id: UUID,
    user_id: UUID,
    now: datetime,
) -> Reservation:
    reservation = session.scalar(
        select(Reservation)
        .where(
            Reservation.id == reservation_id,
            Reservation.user_id == user_id,
        )
        .with_for_update()
    )

    if reservation is None:
        raise ReservationNotFoundError

    if reservation.status != ReservationStatus.CONFIRMED:
        raise ReservationNotCancellableError

    performance = session.scalar(
        select(Performance)
        .where(Performance.id == reservation.performance_id)
        .with_for_update()
    )

    if performance is None or now >= performance.starts_at:
        raise ReservationNotCancellableError

    reservation_seats = session.scalars(
        select(ReservationSeat)
        .where(ReservationSeat.reservation_id == reservation.id)
        .with_for_update()
    ).all()

    performance_seat_ids = [
        reservation_seat.performance_seat_id for reservation_seat in reservation_seats
    ]

    performance_seats = session.scalars(
        select(PerformanceSeat)
        .where(PerformanceSeat.id.in_(performance_seat_ids))
        .order_by(PerformanceSeat.id)
        .with_for_update()
    ).all()

    reservation.status = ReservationStatus.CANCELLED
    reservation.cancelled_at = now

    for reservation_seat in reservation_seats:
        reservation_seat.status = ReservationStatus.CANCELLED

    for performance_seat in performance_seats:
        performance_seat.status = PerformanceSeatStatus.AVAILABLE

    session.flush()

    return reservation
