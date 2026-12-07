from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.routing import APIRoute

from app.infrastructure.s3 import open_s3_storage
from app.modules.documents.ports import FileStorage
from app.modules.documents.router import router as documents_router
from app.shared import health
from app.shared.config import Settings, get_settings
from app.shared.db import create_engine, create_session_factory
from app.shared.logging import configure_logging


def create_app(
    settings: Settings | None = None, file_storage: FileStorage | None = None
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings)
    engine = create_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with AsyncExitStack() as stack:
            if file_storage is None:
                app.state.file_storage = await stack.enter_async_context(open_s3_storage(settings))
            yield
            await engine.dispose()

    app = FastAPI(
        title="Paperwise",
        version="0.1.0",
        lifespan=lifespan,
        generate_unique_id_function=_operation_id,
    )
    app.state.settings = settings
    app.state.session_factory = create_session_factory(engine)
    app.state.file_storage = file_storage

    api = APIRouter(prefix="/api")
    api.include_router(health.router)
    api.include_router(documents_router)
    app.include_router(api)
    return app


# Operation ids become function names in the generated frontend client.
def _operation_id(route: APIRoute) -> str:
    return route.name


app = create_app()
