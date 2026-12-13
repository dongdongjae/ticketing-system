from fastapi import APIRouter, HTTPException, status

from ticketing_system.api.dependencies import (
    CurrentTime,
    CurrentUser,
    SessionDep,
)
from ticketing_system.application.reservation_query_service import (
    list_user_reservations,
)
from ticketing_system.application.reservation_service import (
    CreateReservationCommand,
    InvalidSeatSelectionError,
    PerformanceNotBookableError,
    PerformanceNotFoundError,
    SeatNotAvailableError,
    TicketLimitExceededError,
    create_reservation,
)
from ticketing_system.schemas.reservation import (
    CreateReservationRequest,
    ReservationHistoryResponse,
    ReservationResponse,
    ReservationSeatResponse,
)

router = APIRouter(
    prefix="/reservations",
    tags=["reservations"],
)


@router.post(
    "",
    response_model=ReservationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_reservation_api(
    payload: CreateReservationRequest,
    session: SessionDep,
    current_user: CurrentUser,
    now: CurrentTime,
) -> ReservationResponse:
    try:
        reservation = create_reservation(
            session,
            CreateReservationCommand(
                user_id=current_user.id,
                performance_id=payload.performance_id,
                performance_seat_ids=payload.performance_seat_ids,
            ),
            now=now,
        )
        session.commit()
        session.refresh(reservation)
    except PerformanceNotFoundError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Performance not found.",
        ) from error
    except (
        PerformanceNotBookableError,
        SeatNotAvailableError,
        TicketLimitExceededError,
    ) as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error.__class__.__name__),
        ) from error
    except InvalidSeatSelectionError as error:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid seat selection.",
        ) from error

    return ReservationResponse(
        id=reservation.id,
        performance_id=reservation.performance_id,
        status=reservation.status,
        ticket_count=reservation.ticket_count,
        total_amount=reservation.total_amount,
        created_at=reservation.created_at,
        seats=[
            ReservationSeatResponse(
                performance_seat_id=seat.performance_seat_id,
                price=seat.price,
            )
            for seat in reservation.reservation_seats
        ],
    )


@router.get(
    "/me",
    response_model=list[ReservationHistoryResponse],
)
def list_my_reservations(
    session: SessionDep,
    current_user: CurrentUser,
) -> list[ReservationHistoryResponse]:
    return [
        ReservationHistoryResponse.model_validate(reservation)
        for reservation in list_user_reservations(
            session,
            current_user.id,
        )
    ]
