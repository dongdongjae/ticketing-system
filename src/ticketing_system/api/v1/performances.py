from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ticketing_system.api.dependencies import get_db
from ticketing_system.application.performance_query_service import (
    PerformanceNotFoundError,
    get_open_performance,
    get_open_performance_seats,
    list_open_performances,
)
from ticketing_system.schemas.performance import (
    PerformanceResponse,
    PerformanceSeatResponse,
)

router = APIRouter(
    prefix="/performances",
    tags=["performances"],
)

SessionDep = Annotated[Session, Depends(get_db)]


@router.get(
    "",
    response_model=list[PerformanceResponse],
)
def list_performances(
    session: SessionDep,
) -> list[PerformanceResponse]:
    return [
        PerformanceResponse.model_validate(performance)
        for performance in list_open_performances(session)
    ]


@router.get(
    "/{performance_id}",
    response_model=PerformanceResponse,
)
def get_performance(
    performance_id: UUID,
    session: SessionDep,
) -> PerformanceResponse:
    try:
        performance = get_open_performance(
            session,
            performance_id,
        )
    except PerformanceNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Performance not found.",
        ) from error

    return PerformanceResponse.model_validate(performance)


@router.get(
    "/{performance_id}/seats",
    response_model=list[PerformanceSeatResponse],
)
def get_performance_seats(
    performance_id: UUID,
    session: SessionDep,
) -> list[PerformanceSeatResponse]:
    try:
        seats = get_open_performance_seats(
            session,
            performance_id,
        )
    except PerformanceNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Performance not found.",
        ) from error

    return [PerformanceSeatResponse.model_validate(seat) for seat in seats]
