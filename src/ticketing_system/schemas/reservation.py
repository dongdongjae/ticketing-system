from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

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


class ReservationResponse(BaseModel):
    id: UUID
    performance_id: UUID
    status: ReservationStatus
    ticket_count: int
    total_amount: int
    created_at: datetime
    seats: list[ReservationSeatResponse]