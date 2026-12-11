from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from ticketing_system.core.security import verify_password
from ticketing_system.infrastructure.db.models.user import User


def register_user(
    client: TestClient,
    *,
    email: str = "user@example.com",
    password: str = "safe-password",
):
    return client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
        },
    )


def login_user(
    client: TestClient,
    *,
    email: str = "user@example.com",
    password: str = "safe-password",
):
    return client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": password,
        },
    )


def test_register_creates_user(
    client: TestClient,
    session: Session,
) -> None:
    response = register_user(
        client,
        email="USER@EXAMPLE.COM",
    )

    assert response.status_code == 201

    result = response.json()

    assert result["email"] == "user@example.com"
    assert result["role"] == "USER"

    user = session.scalar(
        select(User)
        .where(User.email == "user@example.com")
    )

    assert user is not None
    assert user.password_hash != "safe-password"
    assert verify_password(
        "safe-password",
        user.password_hash,
    )


def test_register_rejects_duplicate_email(
    client: TestClient,
) -> None:
    first_response = register_user(client)
    second_response = register_user(
        client,
        email="USER@example.com",
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_login_returns_access_token(
    client: TestClient,
) -> None:
    register_user(client)

    response = login_user(client)

    assert response.status_code == 200

    result = response.json()

    assert result["token_type"] == "bearer"
    assert result["access_token"]
    assert result["expires_in"] > 0


def test_login_rejects_wrong_password(
    client: TestClient,
) -> None:
    register_user(client)

    response = login_user(
        client,
        password="wrong-password",
    )

    assert response.status_code == 401


def test_get_me_returns_authenticated_user(
    client: TestClient,
) -> None:
    register_user(client)

    login_response = login_user(client)
    access_token = login_response.json()["access_token"]

    response = client.get(
        "/api/v1/me",
        headers={
            "Authorization": f"Bearer {access_token}",
        },
    )

    assert response.status_code == 200
    assert response.json()["email"] == "user@example.com"


def test_get_me_rejects_inactive_user(
    client: TestClient,
    session: Session,
) -> None:
    register_user(client)

    login_response = login_user(client)
    access_token = login_response.json()["access_token"]

    user = session.scalar(
        select(User)
        .where(User.email == "user@example.com")
    )
    assert user is not None

    user.is_active = False
    session.flush()

    response = client.get(
        "/api/v1/me",
        headers={
            "Authorization": f"Bearer {access_token}",
        },
    )

    assert response.status_code == 403