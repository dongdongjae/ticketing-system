from fastapi import FastAPI

from ticketing_system.api.v1.admin_performances import (
    router as admin_performances_router,
)
from ticketing_system.api.v1.auth import router as auth_router
from ticketing_system.api.v1.performances import (
    router as performances_router,
)
from ticketing_system.api.v1.reservations import (
    router as reservations_router,
)

app = FastAPI(
    title="Concert Ticketing API",
    version="0.1.0",
)

app.include_router(
    auth_router,
    prefix="/api/v1",
)

app.include_router(
    performances_router,
    prefix="/api/v1",
)

app.include_router(
    admin_performances_router,
    prefix="/api/v1",
)

app.include_router(
    reservations_router,
    prefix="/api/v1",
)



@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}

