"""Orchestrates the parse -> section -> chunk -> persist pipeline."""
from __future__ import annotations

import logging
from pathlib import Path

from app.config import Settings, get_settings
from app.ingest.chunker import chunk_pages
from app.ingest.models import IngestionReport
from app.ingest.parser import parse_pdf
from app.ingest.sectioner import detect_sections
from app.retrieval.store import write_chunks

logger = logging.getLogger("app.ingest")


class IngestionPipeline:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def run(self, pdf_path: Path) -> IngestionReport:
        if not pdf_path.exists():
            raise FileNotFoundError(pdf_path)

        logger.info("ingest_start path=%s", pdf_path)

        pages = parse_pdf(pdf_path)
        sections = detect_sections(pages)
        chunks = chunk_pages(
            pages=pages,
            sections=sections,
            source_file=pdf_path.name,
        )

        self.settings.index_dir.mkdir(parents=True, exist_ok=True)
        write_chunks(self.settings.chunks_path, chunks)

        from app.retrieval.bm25 import build_bm25_index

        build_bm25_index(chunks, self.settings.bm25_path)

        logger.info(
            "ingest_done pages=%d sections=%d chunks=%d index=%s",
            len(pages),
            len(sections),
            len(chunks),
            self.settings.chunks_path,
        )

        return IngestionReport(
            pages=len(pages),
            sections_detected=len(sections),
            chunks_written=len(chunks),
        )
