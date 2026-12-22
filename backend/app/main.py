from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.admin.router import router as admin_router
from app.admin.waitlist_router import router as waitlist_router
from app.analytics.router import router as analytics_router
from app.assistant.router import router as assistant_router
from app.catalog.router import router as catalog_router
from app.catalog.router_departments import router as departments_router
from app.core.body_limit import BodyLimitMiddleware
from app.core.config import Settings, get_settings
from app.core.db import build_lifespan
from app.core.error_handlers import register_error_handlers
from app.core.logging import TRACE_ID_HEADER, TraceIdMiddleware
from app.core.security_headers import SecurityHeadersMiddleware
from app.ingestion.router import router as ingestion_router
from app.search.router import router as search_router

IMAGES_MOUNT = "/images"
API_PREFIX = "/api"
CORS_MAX_AGE_S = 600


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or get_settings()
    app = FastAPI(title="Cerlume", lifespan=build_lifespan(resolved))
    app.add_middleware(BodyLimitMiddleware)
    app.add_middleware(TraceIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[TRACE_ID_HEADER],
        max_age=CORS_MAX_AGE_S,
    )
    app.add_middleware(SecurityHeadersMiddleware)
    register_error_handlers(app)
    app.include_router(admin_router, prefix=API_PREFIX)
    app.include_router(waitlist_router, prefix=API_PREFIX)
    app.include_router(analytics_router, prefix=API_PREFIX)
    app.include_router(catalog_router, prefix=API_PREFIX)
    app.include_router(departments_router, prefix=API_PREFIX)
    app.include_router(ingestion_router, prefix=API_PREFIX)
    app.include_router(search_router, prefix=API_PREFIX)
    app.include_router(assistant_router, prefix=API_PREFIX)

    if resolved.storage_driver == "local":
        resolved.local_storage_dir.mkdir(parents=True, exist_ok=True)
        app.mount(IMAGES_MOUNT, StaticFiles(directory=resolved.local_storage_dir), name="images")

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
