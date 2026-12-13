import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from testcontainers.community.postgres import PostgresContainer

from ticketing_system.api.dependencies import get_db
from ticketing_system.core.config import get_settings
from ticketing_system.domain.seat_layout import (
    DEFAULT_SECTION_LAYOUTS,
    build_default_seat_layout,
)
from ticketing_system.infrastructure.db.models.seat import Seat
from ticketing_system.infrastructure.db.models.section import Section
from ticketing_system.infrastructure.db.models.venue import Venue
from ticketing_system.main import app

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def postgres_container() -> Iterator[PostgresContainer]:
    with PostgresContainer("postgres:16") as container:
        yield container


@pytest.fixture(scope="session")
def database_url(postgres_container: PostgresContainer) -> str:
    return postgres_container.get_connection_url().replace(
        "postgresql+psycopg2://",
        "postgresql+psycopg://",
    )


@pytest.fixture(scope="session", autouse=True)
def apply_migrations(database_url: str) -> Iterator[None]:
    previous_database_url = os.environ.get("DATABASE_URL")

    os.environ["DATABASE_URL"] = database_url
    get_settings.cache_clear()

    try:
        alembic_config = Config(str(PROJECT_ROOT / "alembic.ini"))
        command.upgrade(alembic_config, "head")
        yield
    finally:
        if previous_database_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous_database_url

        get_settings.cache_clear()


@pytest.fixture(scope="session")
def engine(database_url: str):
    engine = create_engine(database_url)

    yield engine

    engine.dispose()


@pytest.fixture
def session(engine) -> Iterator[Session]:
    connection = engine.connect()
    transaction = connection.begin()

    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
    )

    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def venue_with_2000_seats(session: Session) -> Venue:
    venue = Venue(
        name="Test Arena",
        timezone="Asia/Seoul",
    )
    session.add(venue)
    session.flush()

    sections_by_code: dict[str, Section] = {}

    for layout in DEFAULT_SECTION_LAYOUTS:
        section = Section(
            venue_id=venue.id,
            code=layout.code,
            name=layout.name,
            grade=layout.grade,
            display_order=layout.display_order,
        )
        session.add(section)
        sections_by_code[layout.code] = section

    session.flush()

    session.add_all(
        [
            Seat(
                section_id=sections_by_code[seat.section_code].id,
                row_label=seat.row_label,
                seat_number=seat.seat_number,
                display_code=seat.display_code,
                display_order=seat.display_order,
            )
            for seat in build_default_seat_layout()
        ]
    )
    session.flush()

    return venue


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
