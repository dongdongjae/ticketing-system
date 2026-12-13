from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from ticketing_system.domain.enums import ReservationStatus


class CreateReservationRequest(BaseModel):
    performance_id: UUID
    performance_seat_ids: list[UUID] = Field(
        min_length=1,
        max_length=10,
    )


class ReservationSeatResponse(BaseModel):
    performance_seat_id: UUID
    price: int
    status: ReservationStatus


class ReservationResponse(BaseModel):
    id: UUID
    performance_id: UUID
    status: ReservationStatus
    ticket_count: int
    total_amount: int
    created_at: datetime
    seats: list[ReservationSeatResponse]


class ReservationHistorySeatResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    performance_seat_id: UUID
    display_code: str
    price: int
    status: ReservationStatus


class ReservationHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    performance_id: UUID
    performance_title: str
    starts_at: datetime
    status: ReservationStatus
    ticket_count: int
    total_amount: int
    created_at: datetime
    seats: list[ReservationHistorySeatResponse]
