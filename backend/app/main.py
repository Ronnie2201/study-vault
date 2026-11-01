from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .routers import auth, deadlines, health, notes, subjects


def create_application() -> FastAPI:
    """Application factory for creating the FastAPI app instance"""
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )
    # CORS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Register routers
    app.include_router(health.router, prefix=settings.api_v1_prefix)
    app.include_router(auth.router, prefix=settings.api_v1_prefix)
    app.include_router(subjects.router, prefix=settings.api_v1_prefix)
    app.include_router(notes.router, prefix=settings.api_v1_prefix)
    app.include_router(deadlines.router, prefix=settings.api_v1_prefix)

    return app


app = create_application()
