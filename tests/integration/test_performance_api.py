from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from ticketing_system.api.dependencies import get_db
from ticketing_system.application.performance_service import (
    CreatePerformanceCommand,
    TicketPrices,
    create_performance,
)
from ticketing_system.domain.enums import PerformanceStatus
from ticketing_system.infrastructure.db.models.venue import Venue
from ticketing_system.main import app

KST = ZoneInfo("Asia/Seoul")


@pytest.fixture
def client(session: Session):
    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def create_open_performance(
    session: Session,
    venue: Venue,
):
    performance = create_performance(
        session,
        CreatePerformanceCommand(
            venue_id=venue.id,
            title="Open Concert",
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


def test_list_performances_returns_open_performance(
    client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )

    response = client.get("/api/v1/performances")

    assert response.status_code == 200

    performances = response.json()

    assert len(performances) == 1
    assert performances[0]["id"] == str(performance.id)
    assert performances[0]["remaining_seat_count"] == 2000


def test_get_performance_returns_open_performance(
    client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )

    response = client.get(f"/api/v1/performances/{performance.id}")

    assert response.status_code == 200

    result = response.json()

    assert result["id"] == str(performance.id)
    assert result["title"] == "Open Concert"
    assert result["status"] == "OPEN"
    assert result["remaining_seat_count"] == 2000


def test_get_performance_returns_404_for_draft(
    client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_performance(
        session,
        CreatePerformanceCommand(
            venue_id=venue_with_2000_seats.id,
            title="Draft Concert",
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

    response = client.get(f"/api/v1/performances/{performance.id}")

    assert response.status_code == 404


def test_get_performance_seats_returns_2000_seats(
    client: TestClient,
    session: Session,
    venue_with_2000_seats: Venue,
) -> None:
    performance = create_open_performance(
        session,
        venue_with_2000_seats,
    )

    response = client.get(f"/api/v1/performances/{performance.id}/seats")

    assert response.status_code == 200

    seats = response.json()

    assert len(seats) == 2000
    assert seats[0] == {
        "id": seats[0]["id"],
        "section_code": "VIP",
        "section_name": "VIP석",
        "grade": "VIP",
        "row_label": "A",
        "seat_number": 1,
        "display_code": "VIP-A-01",
        "price": 198000,
        "status": "AVAILABLE",
    }
