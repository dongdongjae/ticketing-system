from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from ticketing_system.application.performance_service import (
    CreatePerformanceCommand,
    TicketPrices,
    create_performance,
)
from ticketing_system.domain.enums import (
    PerformanceStatus,
    UserRole,
)
from ticketing_system.infrastructure.db.models.user import User
from ticketing_system.infrastructure.db.models.venue import Venue

KST = ZoneInfo("Asia/Seoul")

def create_draft_performance(
    session: Session,
    venue: Venue,
):
    return create_performance(
        session,
        CreatePerformanceCommand(
            venue_id=venue.id,
            title="Admin Test Concert",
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


def register_and_login(
    client: TestClient,
    *,
    email: str,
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


def make_admin(
    session: Session,
    *,
    email: str,
) -> None:
    user = session.scalar(
        select(User).where(User.email == email)
    )
    assert user is not None

    user.role = UserRole.ADMIN
    session.flush()


def bearer_headers(access_token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {access_token}",
    }


def test_open_performance_rejects_regular_user(
    client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_draft_performance(
        session,
        venue_with_2000_seats,
    )
    access_token = register_and_login(
        client,
        email="user@example.com",
    )

    response = client.post(
        f"/api/v1/admin/performances/{performance.id}/open",
        headers=bearer_headers(access_token),
    )

    assert response.status_code == 403
    assert performance.status == PerformanceStatus.DRAFT


def test_admin_can_open_draft_performance(
    client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_draft_performance(
        session,
        venue_with_2000_seats,
    )
    email = "admin@example.com"
    access_token = register_and_login(client, email=email)
    make_admin(session, email=email)

    response = client.post(
        f"/api/v1/admin/performances/{performance.id}/open",
        headers=bearer_headers(access_token),
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": str(performance.id),
        "status": "OPEN",
    }

    session.refresh(performance)
    assert performance.status == PerformanceStatus.OPEN


def test_opened_performance_is_publicly_visible(
    client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_draft_performance(
        session,
        venue_with_2000_seats,
    )
    email = "admin@example.com"
    access_token = register_and_login(client, email=email)
    make_admin(session, email=email)

    open_response = client.post(
        f"/api/v1/admin/performances/{performance.id}/open",
        headers=bearer_headers(access_token),
    )
    assert open_response.status_code == 200

    response = client.get(
        f"/api/v1/performances/{performance.id}"
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(performance.id)
    assert response.json()["status"] == "OPEN"


def test_open_performance_rejects_non_draft_status(
    client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_draft_performance(
        session,
        venue_with_2000_seats,
    )
    email = "admin@example.com"
    access_token = register_and_login(client, email=email)
    make_admin(session, email=email)

    first_response = client.post(
        f"/api/v1/admin/performances/{performance.id}/open",
        headers=bearer_headers(access_token),
    )
    second_response = client.post(
        f"/api/v1/admin/performances/{performance.id}/open",
        headers=bearer_headers(access_token),
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 409


def test_open_performance_returns_404_for_unknown_id(
    client: TestClient,
    session: Session,
) -> None:
    email = "admin@example.com"
    access_token = register_and_login(client, email=email)
    make_admin(session, email=email)

    response = client.post(
        f"/api/v1/admin/performances/{uuid4()}/open",
        headers=bearer_headers(access_token),
    )

    assert response.status_code == 404


def test_admin_can_close_open_performance(
    client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_draft_performance(
        session,
        venue_with_2000_seats,
    )
    email = "admin@example.com"
    access_token = register_and_login(client, email=email)
    make_admin(session, email=email)

    open_response = client.post(
        f"/api/v1/admin/performances/{performance.id}/open",
        headers=bearer_headers(access_token),
    )
    close_response = client.post(
        f"/api/v1/admin/performances/{performance.id}/close",
        headers=bearer_headers(access_token),
    )

    assert open_response.status_code == 200
    assert close_response.status_code == 200
    assert close_response.json()["status"] == "CLOSED"


def test_close_rejects_draft_performance(
    client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_draft_performance(
        session,
        venue_with_2000_seats,
    )
    email = "admin@example.com"
    access_token = register_and_login(client, email=email)
    make_admin(session, email=email)

    response = client.post(
        f"/api/v1/admin/performances/{performance.id}/close",
        headers=bearer_headers(access_token),
    )

    assert response.status_code == 409


def test_admin_can_cancel_closed_performance(
    client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_draft_performance(
        session,
        venue_with_2000_seats,
    )
    email = "admin@example.com"
    access_token = register_and_login(client, email=email)
    make_admin(session, email=email)

    client.post(
        f"/api/v1/admin/performances/{performance.id}/open",
        headers=bearer_headers(access_token),
    )
    client.post(
        f"/api/v1/admin/performances/{performance.id}/close",
        headers=bearer_headers(access_token),
    )
    response = client.post(
        f"/api/v1/admin/performances/{performance.id}/cancel",
        headers=bearer_headers(access_token),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"


def test_cancel_rejects_cancelled_performance(
    client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_draft_performance(
        session,
        venue_with_2000_seats,
    )
    email = "admin@example.com"
    access_token = register_and_login(client, email=email)
    make_admin(session, email=email)

    first_response = client.post(
        f"/api/v1/admin/performances/{performance.id}/cancel",
        headers=bearer_headers(access_token),
    )
    second_response = client.post(
        f"/api/v1/admin/performances/{performance.id}/cancel",
        headers=bearer_headers(access_token),
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 409
