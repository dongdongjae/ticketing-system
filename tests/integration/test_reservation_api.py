from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from ticketing_system.api.dependencies import get_current_time
from ticketing_system.application.performance_service import (
    CreatePerformanceCommand,
    TicketPrices,
    create_performance,
)
from ticketing_system.domain.enums import (
    PerformanceSeatStatus,
    PerformanceStatus,
)
from ticketing_system.infrastructure.db.models.performance_seat import (
    PerformanceSeat,
)
from ticketing_system.infrastructure.db.models.venue import Venue
from ticketing_system.main import app

KST = ZoneInfo("Asia/Seoul")
BOOKING_NOW = datetime(2027, 2, 25, 12, 0, tzinfo=KST)


@pytest.fixture
def booking_client(client: TestClient):
    app.dependency_overrides[get_current_time] = lambda: BOOKING_NOW

    yield client

    app.dependency_overrides.pop(get_current_time, None)


def register_and_login(
    client: TestClient,
    *,
    email: str = "reservation-api@example.com",
) -> str:
    register_response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "safe-password",
        },
    )
    assert register_response.status_code == 201

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": "safe-password",
        },
    )
    assert login_response.status_code == 200

    return login_response.json()["access_token"]


def auth_headers(access_token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {access_token}",
    }


def create_open_performance(
    session: Session,
    venue: Venue,
):
    performance = create_performance(
        session,
        CreatePerformanceCommand(
            venue_id=venue.id,
            title="Reservation API Concert",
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


def test_create_reservation_returns_201(
    booking_client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    seats = get_performance_seats(session, performance.id, count=2)
    access_token = register_and_login(booking_client)

    response = booking_client.post(
        "/api/v1/reservations",
        headers=auth_headers(access_token),
        json={
            "performance_id": str(performance.id),
            "performance_seat_ids": [str(seat.id) for seat in seats],
        },
    )

    assert response.status_code == 201

    result = response.json()

    assert result["performance_id"] == str(performance.id)
    assert result["status"] == "CONFIRMED"
    assert result["ticket_count"] == 2
    assert result["total_amount"] == sum(seat.price for seat in seats)
    assert len(result["seats"]) == 2

    session.expire_all()

    persisted_seats = get_performance_seats(
        session,
        performance.id,
        count=2,
    )
    assert {seat.status for seat in persisted_seats} == {
        PerformanceSeatStatus.SOLD,
    }


def test_create_reservation_requires_authentication(
    booking_client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    seat = get_performance_seats(session, performance.id, count=1)[0]

    response = booking_client.post(
        "/api/v1/reservations",
        json={
            "performance_id": str(performance.id),
            "performance_seat_ids": [str(seat.id)],
        },
    )

    assert response.status_code == 401


def test_create_reservation_rejects_sold_seat(
    booking_client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    seat = get_performance_seats(session, performance.id, count=1)[0]
    access_token = register_and_login(booking_client)

    payload = {
        "performance_id": str(performance.id),
        "performance_seat_ids": [str(seat.id)],
    }

    first_response = booking_client.post(
        "/api/v1/reservations",
        headers=auth_headers(access_token),
        json=payload,
    )
    second_response = booking_client.post(
        "/api/v1/reservations",
        headers=auth_headers(access_token),
        json=payload,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_create_reservation_rejects_more_than_four_tickets(
    booking_client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    seats = get_performance_seats(session, performance.id, count=5)
    access_token = register_and_login(booking_client)

    response = booking_client.post(
        "/api/v1/reservations",
        headers=auth_headers(access_token),
        json={
            "performance_id": str(performance.id),
            "performance_seat_ids": [str(seat.id) for seat in seats],
        },
    )

    assert response.status_code == 409


def test_create_reservation_rejects_duplicate_seat_id(
    booking_client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    seat = get_performance_seats(session, performance.id, count=1)[0]
    access_token = register_and_login(booking_client)

    response = booking_client.post(
        "/api/v1/reservations",
        headers=auth_headers(access_token),
        json={
            "performance_id": str(performance.id),
            "performance_seat_ids": [str(seat.id), str(seat.id)],
        },
    )

    assert response.status_code == 422


def test_create_reservation_returns_404_for_unknown_performance(
    booking_client: TestClient,
) -> None:
    access_token = register_and_login(booking_client)

    response = booking_client.post(
        "/api/v1/reservations",
        headers=auth_headers(access_token),
        json={
            "performance_id": str(uuid4()),
            "performance_seat_ids": [str(uuid4())],
        },
    )

    assert response.status_code == 404


def test_list_my_reservations_returns_only_current_users_data(
    booking_client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    seats = get_performance_seats(session, performance.id, count=2)

    first_user_token = register_and_login(
        booking_client,
        email="first-user@example.com",
    )
    second_user_token = register_and_login(
        booking_client,
        email="second-user@example.com",
    )

    first_reservation_response = booking_client.post(
        "/api/v1/reservations",
        headers=auth_headers(first_user_token),
        json={
            "performance_id": str(performance.id),
            "performance_seat_ids": [str(seats[0].id)],
        },
    )
    second_reservation_response = booking_client.post(
        "/api/v1/reservations",
        headers=auth_headers(second_user_token),
        json={
            "performance_id": str(performance.id),
            "performance_seat_ids": [str(seats[1].id)],
        },
    )

    assert first_reservation_response.status_code == 201
    assert second_reservation_response.status_code == 201

    response = booking_client.get(
        "/api/v1/reservations/me",
        headers=auth_headers(first_user_token),
    )

    assert response.status_code == 200

    reservations = response.json()

    assert len(reservations) == 1
    assert reservations[0]["id"] == first_reservation_response.json()["id"]
    assert reservations[0]["performance_id"] == str(performance.id)
    assert reservations[0]["performance_title"] == "Reservation API Concert"
    assert reservations[0]["starts_at"]
    assert reservations[0]["ticket_count"] == 1
    assert reservations[0]["seats"] == [
        {
            "performance_seat_id": str(seats[0].id),
            "display_code": seats[0].seat.display_code,
            "price": seats[0].price,
            "status": "CONFIRMED",
        }
    ]


def test_list_my_reservations_requires_authentication(
    booking_client: TestClient,
) -> None:
    response = booking_client.get("/api/v1/reservations/me")

    assert response.status_code == 401


def test_cancel_reservation_releases_seat_for_rebooking(
    booking_client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    seat = get_performance_seats(session, performance.id, count=1)[0]

    first_user_token = register_and_login(
        booking_client,
        email="first-user@example.com",
    )
    second_user_token = register_and_login(
        booking_client,
        email="second-user@example.com",
    )

    create_response = booking_client.post(
        "/api/v1/reservations",
        headers=auth_headers(first_user_token),
        json={
            "performance_id": str(performance.id),
            "performance_seat_ids": [str(seat.id)],
        },
    )
    assert create_response.status_code == 201

    reservation_id = create_response.json()["id"]

    cancel_response = booking_client.post(
        f"/api/v1/reservations/{reservation_id}/cancel",
        headers=auth_headers(first_user_token),
    )

    assert cancel_response.status_code == 200
    assert cancel_response.json()["status"] == "CANCELLED"
    assert cancel_response.json()["seats"][0]["status"] == "CANCELLED"

    session.expire_all()

    released_seat = session.get(PerformanceSeat, seat.id)
    assert released_seat is not None
    assert released_seat.status == PerformanceSeatStatus.AVAILABLE

    rebook_response = booking_client.post(
        "/api/v1/reservations",
        headers=auth_headers(second_user_token),
        json={
            "performance_id": str(performance.id),
            "performance_seat_ids": [str(seat.id)],
        },
    )

    assert rebook_response.status_code == 201


def test_cancel_reservation_rejects_another_users_reservation(
    booking_client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    seat = get_performance_seats(session, performance.id, count=1)[0]

    owner_token = register_and_login(
        booking_client,
        email="owner@example.com",
    )
    other_user_token = register_and_login(
        booking_client,
        email="other@example.com",
    )

    create_response = booking_client.post(
        "/api/v1/reservations",
        headers=auth_headers(owner_token),
        json={
            "performance_id": str(performance.id),
            "performance_seat_ids": [str(seat.id)],
        },
    )
    reservation_id = create_response.json()["id"]

    response = booking_client.post(
        f"/api/v1/reservations/{reservation_id}/cancel",
        headers=auth_headers(other_user_token),
    )

    assert response.status_code == 404


def test_cancel_reservation_rejects_already_cancelled_reservation(
    booking_client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    seat = get_performance_seats(session, performance.id, count=1)[0]
    access_token = register_and_login(booking_client)

    create_response = booking_client.post(
        "/api/v1/reservations",
        headers=auth_headers(access_token),
        json={
            "performance_id": str(performance.id),
            "performance_seat_ids": [str(seat.id)],
        },
    )
    reservation_id = create_response.json()["id"]

    first_response = booking_client.post(
        f"/api/v1/reservations/{reservation_id}/cancel",
        headers=auth_headers(access_token),
    )
    second_response = booking_client.post(
        f"/api/v1/reservations/{reservation_id}/cancel",
        headers=auth_headers(access_token),
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 409


def test_cancel_reservation_rejects_after_performance_starts(
    booking_client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )
    seat = get_performance_seats(session, performance.id, count=1)[0]
    access_token = register_and_login(booking_client)

    create_response = booking_client.post(
        "/api/v1/reservations",
        headers=auth_headers(access_token),
        json={
            "performance_id": str(performance.id),
            "performance_seat_ids": [str(seat.id)],
        },
    )
    assert create_response.status_code == 201

    reservation_id = create_response.json()["id"]

    app.dependency_overrides[get_current_time] = lambda: datetime(
        2027,
        3,
        20,
        19,
        0,
        tzinfo=KST,
    )

    response = booking_client.post(
        f"/api/v1/reservations/{reservation_id}/cancel",
        headers=auth_headers(access_token),
    )

    assert response.status_code == 409


def test_cancel_reservation_returns_404_for_unknown_id(
    booking_client: TestClient,
) -> None:
    access_token = register_and_login(booking_client)

    response = booking_client.post(
        f"/api/v1/reservations/{uuid4()}/cancel",
        headers=auth_headers(access_token),
    )

    assert response.status_code == 404


def test_cancel_reservation_requires_authentication(
    booking_client: TestClient,
) -> None:
    response = booking_client.post(
        f"/api/v1/reservations/{uuid4()}/cancel",
    )

    assert response.status_code == 401
