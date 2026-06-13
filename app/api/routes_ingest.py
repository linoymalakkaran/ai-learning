"""POST /ingest - optional in-process ingestion trigger."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from app.api.schemas import IngestRequest, IngestResponse
from app.config import Settings, get_settings
from app.ingest.pipeline import IngestionPipeline

router = APIRouter(tags=["ingest"])


@router.post("/ingest", response_model=IngestResponse)
async def ingest(
    payload: IngestRequest,
    settings: Settings = Depends(get_settings),
) -> IngestResponse:
    pdf_path = Path(payload.pdf_path) if payload.pdf_path else settings.data_dir / settings.pdf_filename
    if not pdf_path.exists():
        raise HTTPException(status_code=400, detail=f"pdf not found: {pdf_path}")

    pipeline = IngestionPipeline(settings=settings)
    report = pipeline.run(pdf_path)
    return IngestResponse(
        chunks_written=report.chunks_written,
        sections_detected=report.sections_detected,
        pages=report.pages,
        index_path=str(settings.chunks_path),
    )
