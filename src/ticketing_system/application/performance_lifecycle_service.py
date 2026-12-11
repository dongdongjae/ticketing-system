from uuid import UUID

from sqlalchemy.orm import Session

from ticketing_system.domain.enums import PerformanceStatus
from ticketing_system.infrastructure.db.models.performance import Performance


class PerformanceNotFoundError(Exception):
    pass


class InvalidPerformanceStatusError(Exception):
    pass


def open_performance(
    session: Session,
    performance_id: UUID,
) -> Performance:
    performance = session.get(Performance, performance_id)

    if performance is None:
        raise PerformanceNotFoundError

    if performance.status != PerformanceStatus.DRAFT:
        raise InvalidPerformanceStatusError

    performance.status = PerformanceStatus.OPEN
    session.flush()

    return performance