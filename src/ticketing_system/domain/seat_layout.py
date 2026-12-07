from dataclasses import dataclass
from string import ascii_uppercase

from ticketing_system.domain.enums import SeatGrade


@dataclass(frozen=True, slots=True)
class SectionLayout:
    code: str
    name: str
    grade: SeatGrade
    row_count: int
    seats_per_row: int
    display_order: int


@dataclass(frozen=True, slots=True)
class SeatLayout:
    section_code: str
    row_label: str
    seat_number: int
    display_code: str
    display_order: int


DEFAULT_SECTION_LAYOUTS: tuple[SectionLayout, ...] = (
    SectionLayout(
        code="VIP",
        name="VIP석",
        grade=SeatGrade.VIP,
        row_count=10,
        seats_per_row=20,
        display_order=1,
    ),
    SectionLayout(
        code="R-L",
        name="R석 좌측",
        grade=SeatGrade.R,
        row_count=20,
        seats_per_row=20,
        display_order=2,
    ),
    SectionLayout(
        code="R-R",
        name="R석 우측",
        grade=SeatGrade.R,
        row_count=20,
        seats_per_row=20,
        display_order=3,
    ),
    SectionLayout(
        code="S-L",
        name="S석 좌측",
        grade=SeatGrade.S,
        row_count=20,
        seats_per_row=20,
        display_order=4,
    ),
    SectionLayout(
        code="S-C",
        name="S석 중앙",
        grade=SeatGrade.S,
        row_count=20,
        seats_per_row=10,
        display_order=5,
    ),
    SectionLayout(
        code="S-R",
        name="S석 우측",
        grade=SeatGrade.S,
        row_count=20,
        seats_per_row=20,
        display_order=6,
    ),
)


def build_default_seat_layout() -> tuple[SeatLayout, ...]:
    seats: list[SeatLayout] = []
    display_order = 1

    for section in DEFAULT_SECTION_LAYOUTS:
        for row_index in range(section.row_count):
            row_label = ascii_uppercase[row_index]

            for seat_number in range(1, section.seats_per_row + 1):
                seats.append(
                    SeatLayout(
                        section_code=section.code,
                        row_label=row_label,
                        seat_number=seat_number,
                        display_code=(
                            f"{section.code}-{row_label}-{seat_number:02d}"
                        ),
                        display_order=display_order,
                    )
                )
                display_order += 1

    return tuple(seats)