from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from ticketing_system.domain.enums import SeatGrade
from ticketing_system.infrastructure.db.models.performance import Performance
from ticketing_system.infrastructure.db.models.performance_seat import (
    PerformanceSeat,
)
from ticketing_system.infrastructure.db.models.seat import Seat
from ticketing_system.infrastructure.db.models.section import Section
from ticketing_system.infrastructure.db.models.venue import Venue


class VenueNotFoundError(Exception):
    pass


class VenueHasNoSeatsError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class TicketPrices:
    vip: int
    r: int
    s: int

    def __post_init__(self) -> None:
        if any(price < 0 for price in (self.vip, self.r, self.s)):
            raise ValueError("Ticket prices must be non-negative.")

    def for_grade(self, grade: SeatGrade) -> int:
        prices = {
            SeatGrade.VIP: self.vip,
            SeatGrade.R: self.r,
            SeatGrade.S: self.s,
        }
        return prices[grade]


@dataclass(frozen=True, slots=True)
class CreatePerformanceCommand:
    venue_id: UUID
    title: str
    starts_at: datetime
    booking_opens_at: datetime
    booking_closes_at: datetime
    prices: TicketPrices
    description: str | None = None


def create_performance(
    session: Session,
    command: CreatePerformanceCommand,
) -> Performance:
    if not command.title.strip():
        raise ValueError("Performance title must not be blank.")

    if not (
        command.booking_opens_at
        < command.booking_closes_at
        <= command.starts_at
    ):
        raise ValueError("Invalid booking period.")

    venue = session.get(Venue, command.venue_id)

    if venue is None:
        raise VenueNotFoundError(
            f"Venue not found: {command.venue_id}"
        )

    seat_rows = session.execute(
        select(Seat, Section.grade)
        .join(Section, Seat.section_id == Section.id)
        .where(Section.venue_id == command.venue_id)
        .order_by(Section.display_order, Seat.display_order)
    ).all()

    if not seat_rows:
        raise VenueHasNoSeatsError(
            f"Venue has no seats: {command.venue_id}"
        )

    performance = Performance(
        venue_id=command.venue_id,
        title=command.title.strip(),
        description=command.description,
        starts_at=command.starts_at,
        booking_opens_at=command.booking_opens_at,
        booking_closes_at=command.booking_closes_at,
        max_tickets_per_user=4,
    )
    session.add(performance)
    session.flush()

    performance_seats = [
        PerformanceSeat(
            performance_id=performance.id,
            seat_id=seat.id,
            price=command.prices.for_grade(grade),
        )
        for seat, grade in seat_rows
    ]

    session.add_all(performance_seats)
    session.flush()

    return performance