from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import Settings, get_settings
from app.core.db import build_lifespan
from app.core.error_handlers import register_error_handlers
from app.core.logging import TRACE_ID_HEADER, TraceIdMiddleware

IMAGES_MOUNT = "/images"


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or get_settings()
    app = FastAPI(title="Cerlume", lifespan=build_lifespan(resolved))
    app.add_middleware(TraceIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[TRACE_ID_HEADER],
    )
    register_error_handlers(app)

    if resolved.storage_driver == "local":
        resolved.local_storage_dir.mkdir(parents=True, exist_ok=True)
        app.mount(IMAGES_MOUNT, StaticFiles(directory=resolved.local_storage_dir), name="images")

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
