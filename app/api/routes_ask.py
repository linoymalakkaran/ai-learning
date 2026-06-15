"""POST /ask route - RAG endpoint orchestrating retrieval, safety, and LLM."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from app.api.schemas import AskRequest, AskResponse
from app.config import Settings, get_settings

router = APIRouter(tags=["ask"])

_ALLOWED_PROVIDERS = ("deterministic", "azure_openai")


@router.post("/ask", response_model=AskResponse)
async def ask(
    payload: AskRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
    x_llm_provider: str | None = Header(
        default=None,
        alias="X-Llm-Provider",
        description=(
            "Optional per-request LLM override. Requires ENABLE_LLM_OVERRIDE=true. "
            "Allowed values: 'deterministic', 'azure_openai'."
        ),
    ),
) -> AskResponse:
    from app.services.ask_service import AskService

    if not settings.chunks_path.exists():
        raise HTTPException(status_code=503, detail="index not built - run cli.ingest first")

    llm_override: str | None = None
    if x_llm_provider:
        if not settings.enable_llm_override:
            raise HTTPException(
                status_code=403,
                detail=(
                    "LLM override is disabled. Set ENABLE_LLM_OVERRIDE=true to allow "
                    "the X-Llm-Provider header."
                ),
            )
        if x_llm_provider not in _ALLOWED_PROVIDERS:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Invalid X-Llm-Provider value '{x_llm_provider}'. "
                    f"Allowed: {', '.join(_ALLOWED_PROVIDERS)}."
                ),
            )
        llm_override = x_llm_provider

    try:
        service = AskService.from_settings(settings, llm_override=llm_override)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return service.answer(
        student_id=payload.student_id,
        question=payload.question,
        grade_level=payload.grade_level,
        request_id=request.state.request_id,
    )
