from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.health import router as health_router
from app.api.offers import router as offers_router
from app.api.problems import install_problem_handlers
from app.api.profile import router as profile_router
from app.api.sync import router as sync_router
from app.application.ports import Clock
from app.composition import open_services
from app.infrastructure.clock import SystemClock
from app.settings import Settings


def create_app(settings: Settings | None = None, clock: Clock | None = None) -> FastAPI:
    resolved = settings if settings is not None else Settings()
    resolved_clock = clock if clock is not None else SystemClock()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        with open_services(resolved, resolved_clock) as services:
            app.state.services = services
            yield

    app = FastAPI(title="JobFinder", version="0.1.0", lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=resolved.allowed_hosts)
    install_problem_handlers(app)
    app.include_router(health_router, prefix="/api/v1")
    app.include_router(offers_router, prefix="/api/v1")
    app.include_router(profile_router, prefix="/api/v1")
    app.include_router(sync_router, prefix="/api/v1")
    return app


app = create_app()
