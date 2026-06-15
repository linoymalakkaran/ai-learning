"""GET /health endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app import __version__
from app.api.schemas import HealthResponse
from app.config import Settings, get_settings

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    return HealthResponse(
        status="ok",
        version=__version__,
        index_loaded=settings.chunks_path.exists(),
        llm_provider=settings.llm_provider,
        llm_override_enabled=settings.enable_llm_override,
    )
