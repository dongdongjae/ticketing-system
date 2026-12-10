from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from ticketing_system.domain.enums import (
    PerformanceSeatStatus,
    PerformanceStatus,
    SeatGrade,
)


class PerformanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    venue_name: str
    starts_at: datetime
    booking_opens_at: datetime
    booking_closes_at: datetime
    status: PerformanceStatus
    remaining_seat_count: int


class PerformanceSeatResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    section_code: str
    section_name: str
    grade: SeatGrade
    row_label: str
    seat_number: int
    display_code: str
    price: int
    status: PerformanceSeatStatus
