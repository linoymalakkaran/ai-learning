"""Placeholder /ask route - real implementation lands in Phase 04."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.schemas import AskRequest, AskResponse
from app.config import Settings, get_settings

router = APIRouter(tags=["ask"])


@router.post("/ask", response_model=AskResponse)
async def ask(
    payload: AskRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
) -> AskResponse:
    from app.services.ask_service import AskService

    if not settings.chunks_path.exists():
        raise HTTPException(status_code=503, detail="index not built - run cli.ingest first")

    service = AskService.from_settings(settings)
    return service.answer(
        student_id=payload.student_id,
        question=payload.question,
        grade_level=payload.grade_level,
        request_id=request.state.request_id,
    )
