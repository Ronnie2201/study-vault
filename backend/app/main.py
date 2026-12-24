import sentry_sdk
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from sentry_sdk.integrations.fastapi import FastApiIntegration

from .config import settings
from .routers import (
    attachments,
    auth,
    dashboard,
    deadlines,
    health,
    library,
    notes,
    personal_pdfs,
    recommendations,
    search,
    subjects,
)


def create_application() -> FastAPI:
    """Application factory for creating the FastAPI app instance"""
    if settings.sentry_dsn:
        sentry_sdk.init(
            dsn=settings.sentry_dsn,
            integrations=[FastApiIntegration()],
            traces_sample_rate=settings.sentry_traces_sample_rate,
            send_default_pii=False,
        )

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )
    # CORS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            origin.strip()
            for origin in settings.cors_origins.split(",")
            if origin.strip()
        ],
        allow_methods=["*"],
        allow_headers=["*"],
        allow_credentials=True,
    )

    # Register routers
    app.include_router(health.router, prefix=settings.api_v1_prefix)
    app.include_router(auth.router, prefix=settings.api_v1_prefix)
    app.include_router(subjects.router, prefix=settings.api_v1_prefix)
    app.include_router(notes.router, prefix=settings.api_v1_prefix)
    app.include_router(deadlines.router, prefix=settings.api_v1_prefix)
    app.include_router(dashboard.router, prefix=settings.api_v1_prefix)
    app.include_router(recommendations.router, prefix=settings.api_v1_prefix)
    app.include_router(search.router, prefix=settings.api_v1_prefix)
    app.include_router(attachments.router, prefix=settings.api_v1_prefix)
    app.include_router(library.router, prefix=settings.api_v1_prefix)
    app.include_router(personal_pdfs.router, prefix=settings.api_v1_prefix)
    Instrumentator().instrument(app).expose(app, include_in_schema=False)

    return app


app = create_application()
