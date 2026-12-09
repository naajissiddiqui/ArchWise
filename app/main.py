"""FastAPI application entrypoint for ArchWise (Neon PostgreSQL + LangGraph + Gemini)."""

import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.config.settings import Settings, configure_logging, get_settings
from app.db.connection import DatabaseConfigError, ensure_windows_selector_event_loop
from app.graph.nodes import WorkflowNodes
from app.services.project_service import ProjectService

ensure_windows_selector_event_loop()
logger = logging.getLogger(__name__)


def create_app(
    *,
    settings: Optional[Settings] = None,
    nodes: Optional[WorkflowNodes] = None,
    project_service: Optional[ProjectService] = None,
) -> FastAPI:
    """Create and configure the ArchWise FastAPI application."""
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        service = project_service or ProjectService(settings=cfg, nodes=nodes)
        application.state.project_service = service

        if cfg.has_database_url:
            try:
                await service.initialize()
            except Exception as exc:
                logger.error("Failed to initialize Neon PostgreSQL on startup: %s", exc)
        else:
            logger.warning(
                "DATABASE_URL is not configured. Configure Neon PostgreSQL in .env before running workflows."
            )

        yield
        await service.shutdown()

    app = FastAPI(
        title="ArchWise API",
        description=(
            "Autonomous Multi-Agent AI Software Architecture Designer powered by "
            "LangGraph, Google Gemini, and Neon PostgreSQL."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    @app.exception_handler(DatabaseConfigError)
    async def db_config_error_handler(_request: Request, exc: DatabaseConfigError):
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": str(exc)},
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router)
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    cfg = get_settings()
    uvicorn.run(
        "app.main:app",
        host=cfg.api_host,
        port=cfg.api_port,
        loop="app.db.connection:selector_loop_factory",
    )
