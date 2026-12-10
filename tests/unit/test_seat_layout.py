from collections import Counter

from ticketing_system.domain.seat_layout import build_default_seat_layout


def test_default_layout_has_2000_seats() -> None:
    seats = build_default_seat_layout()

    assert len(seats) == 2000


def test_default_layout_has_expected_section_counts() -> None:
    seats = build_default_seat_layout()

    seat_counts = Counter(seat.section_code for seat in seats)

    assert seat_counts == {
        "VIP": 200,
        "R-L": 400,
        "R-R": 400,
        "S-L": 400,
        "S-C": 200,
        "S-R": 400,
    }


def test_default_layout_has_unique_display_codes() -> None:
    seats = build_default_seat_layout()

    display_codes = {seat.display_code for seat in seats}

    assert len(display_codes) == 2000


def test_default_layout_contains_expected_seats() -> None:
    seats = build_default_seat_layout()

    display_codes = {seat.display_code for seat in seats}

    assert {
        "VIP-A-01",
        "VIP-J-20",
        "R-L-C-12",
        "S-C-T-10",
        "S-R-T-20",
    }.issubset(display_codes)


def test_default_layout_has_sequential_display_order() -> None:
    seats = build_default_seat_layout()

    assert [seat.display_order for seat in seats] == list(range(1, 2001))
