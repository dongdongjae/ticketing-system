from uuid import UUID

from pydantic import BaseModel, ConfigDict

from ticketing_system.domain.enums import PerformanceStatus


class PerformanceStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: PerformanceStatus
