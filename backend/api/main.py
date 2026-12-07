from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.cases import router as cases_router
from backend.api.documents import router as documents_router
from backend.config.settings import get_settings
from backend.db.database import init_db
from backend.insurers.router import router as insurers_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="DuCO-Agent API",
        description="Agentic Multi-Modal Dual Insurance Coordination Platform",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["*"],
    )

    app.include_router(insurers_router)
    app.include_router(cases_router)
    app.include_router(documents_router)

    @app.get("/api/health")
    def health_check():
        return {
            "status": "ok",
            "service": "DuCO-Agent",
            "mock_mode_enabled": True,
            "gemini_configured": bool(settings.gemini_api_key),
        }

    return app


app = create_app()
