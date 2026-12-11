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


def close_performance(
    session: Session,
    performance_id: UUID,
) -> Performance:
    performance = session.get(Performance, performance_id)

    if performance is None:
        raise PerformanceNotFoundError

    if performance.status != PerformanceStatus.OPEN:
        raise InvalidPerformanceStatusError

    performance.status = PerformanceStatus.CLOSED
    session.flush()

    return performance


def cancel_performance(
    session: Session,
    performance_id: UUID,
) -> Performance:
    performance = session.get(Performance, performance_id)

    if performance is None:
        raise PerformanceNotFoundError

    if performance.status not in {
        PerformanceStatus.DRAFT,
        PerformanceStatus.OPEN,
        PerformanceStatus.CLOSED,
    }:
        raise InvalidPerformanceStatusError

    performance.status = PerformanceStatus.CANCELLED
    session.flush()

    return performance
