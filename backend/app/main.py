from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.health import router as health_router
from app.settings import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings if settings is not None else Settings()
    app = FastAPI(title="JobFinder", version="0.1.0")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=resolved.allowed_hosts)
    app.include_router(health_router, prefix="/api/v1")
    return app


app = create_app()
