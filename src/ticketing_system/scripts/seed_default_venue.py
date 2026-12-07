from sqlalchemy import select
from sqlalchemy.orm import Session

from ticketing_system.domain.seat_layout import (
    DEFAULT_SECTION_LAYOUTS,
    build_default_seat_layout,
)
from ticketing_system.infrastructure.db.models.section import Section
from ticketing_system.infrastructure.db.models.seat import Seat
from ticketing_system.infrastructure.db.models.venue import Venue
from ticketing_system.infrastructure.db.session import SessionLocal

DEFAULT_VENUE_NAME = "Seoul Arena"
DEFAULT_VENUE_TIMEZONE = "Asia/Seoul"


def seed_default_venue(session: Session) -> str:
    existing_venue = session.scalar(
        select(Venue)
        .where(Venue.name == DEFAULT_VENUE_NAME)
        .limit(1)
    )

    if existing_venue is not None:
        raise ValueError(
            f"Venue already exists: {DEFAULT_VENUE_NAME}"
        )

    venue = Venue(
        name=DEFAULT_VENUE_NAME,
        timezone=DEFAULT_VENUE_TIMEZONE,
    )
    session.add(venue)
    session.flush()

    sections_by_code: dict[str, Section] = {}

    for section_layout in DEFAULT_SECTION_LAYOUTS:
        section = Section(
            venue_id=venue.id,
            code=section_layout.code,
            name=section_layout.name,
            grade=section_layout.grade,
            display_order=section_layout.display_order,
        )
        session.add(section)
        sections_by_code[section.code] = section

    session.flush()

    seats = [
        Seat(
            section_id=sections_by_code[seat_layout.section_code].id,
            row_label=seat_layout.row_label,
            seat_number=seat_layout.seat_number,
            display_code=seat_layout.display_code,
            display_order=seat_layout.display_order,
        )
        for seat_layout in build_default_seat_layout()
    ]

    session.add_all(seats)
    session.flush()

    return str(venue.id)


def main() -> None:
    try:
        with SessionLocal.begin() as session:
            venue_id = seed_default_venue(session)
    except ValueError as error:
        raise SystemExit(str(error)) from error

    print(
        f"Seeded {DEFAULT_VENUE_NAME} with 2,000 seats. "
        f"venue_id={venue_id}"
    )


if __name__ == "__main__":
    main()