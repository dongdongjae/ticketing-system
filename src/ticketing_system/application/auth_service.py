from sqlalchemy import select
from sqlalchemy.orm import Session

from ticketing_system.core.security import (
    hash_password,
    verify_password,
)
from ticketing_system.infrastructure.db.models.user import User


class EmailAlreadyRegisteredError(Exception):
    pass


class InvalidCredentialsError(Exception):
    pass


class InactiveUserError(Exception):
    pass


def normalize_email(email: str) -> str:
    return email.strip().lower()


def register_user(
    session: Session,
    *,
    email: str,
    password: str,
) -> User:
    normalized_email = normalize_email(email)

    existing_user = session.scalar(
        select(User)
        .where(User.email == normalized_email)
        .limit(1)
    )

    if existing_user is not None:
        raise EmailAlreadyRegisteredError(
            f"Email already registered: {normalized_email}"
        )

    user = User(
        email=normalized_email,
        password_hash=hash_password(password),
    )
    session.add(user)
    session.flush()

    return user


def authenticate_user(
    session: Session,
    *,
    email: str,
    password: str,
) -> User:
    normalized_email = normalize_email(email)

    user = session.scalar(
        select(User)
        .where(User.email == normalized_email)
        .limit(1)
    )

    if user is None or not verify_password(
        password,
        user.password_hash,
    ):
        raise InvalidCredentialsError("Invalid email or password.")

    if not user.is_active:
        raise InactiveUserError("Inactive user.")

    return user