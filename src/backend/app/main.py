from fastapi import APIRouter, FastAPI

from app.shared import health
from app.shared.config import Settings, get_settings
from app.shared.logging import configure_logging


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings)

    app = FastAPI(title="Paperwise", version="0.1.0")
    api = APIRouter(prefix="/api")
    api.include_router(health.router)
    app.include_router(api)
    return app


app = create_app()
