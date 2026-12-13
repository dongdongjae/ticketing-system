from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ticketing_system.domain.enums import ReservationStatus
from ticketing_system.infrastructure.db.models.performance_seat import (
    PerformanceSeat,
)
from ticketing_system.infrastructure.db.models.reservation import Reservation
from ticketing_system.infrastructure.db.models.reservation_seat import (
    ReservationSeat,
)


@dataclass(frozen=True, slots=True)
class ReservationSeatView:
    performance_seat_id: UUID
    display_code: str
    price: int
    status: ReservationStatus


@dataclass(frozen=True, slots=True)
class ReservationView:
    id: UUID
    performance_id: UUID
    performance_title: str
    starts_at: datetime
    status: ReservationStatus
    ticket_count: int
    total_amount: int
    created_at: datetime
    seats: list[ReservationSeatView]


def list_user_reservations(
    session: Session,
    user_id: UUID,
) -> list[ReservationView]:
    reservations = session.scalars(
        select(Reservation)
        .options(
            selectinload(Reservation.performance),
            selectinload(Reservation.reservation_seats)
            .selectinload(ReservationSeat.performance_seat)
            .selectinload(PerformanceSeat.seat),
        )
        .where(Reservation.user_id == user_id)
        .order_by(Reservation.created_at.desc())
    ).all()

    return [
        ReservationView(
            id=reservation.id,
            performance_id=reservation.performance_id,
            performance_title=reservation.performance.title,
            starts_at=reservation.performance.starts_at,
            status=reservation.status,
            ticket_count=reservation.ticket_count,
            total_amount=reservation.total_amount,
            created_at=reservation.created_at,
            seats=[
                ReservationSeatView(
                    performance_seat_id=reservation_seat.performance_seat_id,
                    display_code=reservation_seat.performance_seat.seat.display_code,
                    price=reservation_seat.price,
                    status=reservation_seat.status,
                )
                for reservation_seat in reservation.reservation_seats
            ],
        )
        for reservation in reservations
    ]
