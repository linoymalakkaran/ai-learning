"""FastAPI app factory and lifespan."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI

from app import __version__
from app.api.errors import register_exception_handlers
from app.api.routes_ask import router as ask_router
from app.api.routes_health import router as health_router
from app.api.routes_ingest import router as ingest_router
from app.config import get_settings

logger = logging.getLogger("app")


def _configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    _configure_logging()
    settings = get_settings()
    settings.index_dir.mkdir(parents=True, exist_ok=True)
    settings.log_dir.mkdir(parents=True, exist_ok=True)
    logger.info(
        "app_starting env=%s llm_provider=%s index_dir=%s",
        settings.app_env,
        settings.llm_provider,
        settings.index_dir,
    )
    yield
    logger.info("app_stopping")


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI Learning Assistant",
        version=__version__,
        lifespan=lifespan,
    )
    app.include_router(health_router)
    app.include_router(ask_router)
    app.include_router(ingest_router)
    register_exception_handlers(app)
    return app


app = create_app()
