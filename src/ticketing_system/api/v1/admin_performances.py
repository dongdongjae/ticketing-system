from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from ticketing_system.api.dependencies import AdminUser, SessionDep
from ticketing_system.application.performance_lifecycle_service import (
    InvalidPerformanceStatusError,
    PerformanceNotFoundError,
    cancel_performance,
    close_performance,
    open_performance,
)
from ticketing_system.schemas.admin_performance import (
    PerformanceStatusResponse,
)

router = APIRouter(
    prefix="/admin/performances",
    tags=["admin-performances"],
)


@router.post(
    "/{performance_id}/open",
    response_model=PerformanceStatusResponse,
)
def open_draft_performance(
    performance_id: UUID,
    session: SessionDep,
    _: AdminUser,
) -> PerformanceStatusResponse:
    try:
        performance = open_performance(session, performance_id)
        session.commit()
        session.refresh(performance)
    except PerformanceNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Performance not found.",
        ) from error
    except InvalidPerformanceStatusError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only draft performances can be opened.",
        ) from error

    return PerformanceStatusResponse.model_validate(performance)


@router.post(
    "/{performance_id}/close",
    response_model=PerformanceStatusResponse,
)
def close_open_performance(
    performance_id: UUID,
    session: SessionDep,
    _: AdminUser,
) -> PerformanceStatusResponse:
    try:
        performance = close_performance(session, performance_id)
        session.commit()
        session.refresh(performance)
    except PerformanceNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Performance not found.",
        ) from error
    except InvalidPerformanceStatusError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only open performances can be closed.",
        ) from error

    return PerformanceStatusResponse.model_validate(performance)


@router.post(
    "/{performance_id}/cancel",
    response_model=PerformanceStatusResponse,
)
def cancel_performance_by_admin(
    performance_id: UUID,
    session: SessionDep,
    _: AdminUser,
) -> PerformanceStatusResponse:
    try:
        performance = cancel_performance(session, performance_id)
        session.commit()
        session.refresh(performance)
    except PerformanceNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Performance not found.",
        ) from error
    except InvalidPerformanceStatusError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Performance cannot be cancelled.",
        ) from error

    return PerformanceStatusResponse.model_validate(performance)
