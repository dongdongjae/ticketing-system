from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select

from ticketing_system.application.performance_service import (
    CreatePerformanceCommand,
    TicketPrices,
    create_performance,
)
from ticketing_system.infrastructure.db.models.venue import Venue
from ticketing_system.infrastructure.db.session import SessionLocal
from ticketing_system.scripts.seed_default_venue import DEFAULT_VENUE_NAME

KST = ZoneInfo("Asia/Seoul")


def main() -> None:
    with SessionLocal.begin() as session:
        venue_id = session.scalar(
            select(Venue.id)
            .where(Venue.name == DEFAULT_VENUE_NAME)
            .limit(1)
        )

        if venue_id is None:
            raise SystemExit(
                "Seoul Arena does not exist. Run the venue seed first."
            )

        performance = create_performance(
            session=session,
            command=CreatePerformanceCommand(
                venue_id=venue_id,
                title="Seoul Live 2027",
                starts_at=datetime(2027, 3, 20, 19, 0, tzinfo=KST),
                booking_opens_at=datetime(
                    2027,
                    2,
                    20,
                    14,
                    0,
                    tzinfo=KST,
                ),
                booking_closes_at=datetime(
                    2027,
                    3,
                    20,
                    18,
                    0,
                    tzinfo=KST,
                ),
                prices=TicketPrices(
                    vip=198_000,
                    r=143_000,
                    s=99_000,
                ),
                description="Development sample performance.",
            ),
        )

        performance_id = performance.id
        performance_title = performance.title

    print(
        f"Created performance: {performance_title} "
        f"(id={performance_id})"
    )


if __name__ == "__main__":
    main()