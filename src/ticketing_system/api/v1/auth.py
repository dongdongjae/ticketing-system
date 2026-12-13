from fastapi import APIRouter, HTTPException, status

from ticketing_system.api.dependencies import (
    CurrentUser,
    SessionDep,
)
from ticketing_system.application.auth_service import (
    EmailAlreadyRegisteredError,
    InactiveUserError,
    InvalidCredentialsError,
    authenticate_user,
    register_user,
)
from ticketing_system.core.config import get_settings
from ticketing_system.core.security import create_access_token
from ticketing_system.schemas.auth import (
    AccessTokenResponse,
    LoginRequest,
    RegisterRequest,
    UserResponse,
)

router = APIRouter(tags=["auth"])


@router.post(
    "/auth/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest,
    session: SessionDep,
) -> UserResponse:
    try:
        user = register_user(
            session,
            email=str(payload.email),
            password=payload.password,
        )
        session.commit()
        session.refresh(user)
    except EmailAlreadyRegisteredError as error:
        session.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered.",
        ) from error

    return UserResponse.model_validate(user)


@router.post(
    "/auth/login",
    response_model=AccessTokenResponse,
)
def login(
    payload: LoginRequest,
    session: SessionDep,
) -> AccessTokenResponse:
    try:
        user = authenticate_user(
            session,
            email=str(payload.email),
            password=payload.password,
        )
    except InvalidCredentialsError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error
    except InactiveUserError as error:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user.",
        ) from error

    settings = get_settings()

    return AccessTokenResponse(
        access_token=create_access_token(user.id),
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.get(
    "/me",
    response_model=UserResponse,
)
def get_me(
    current_user: CurrentUser,
) -> UserResponse:
    return UserResponse.model_validate(current_user)
