"""PDF parsing - extracts page text with pypdf and normalizes whitespace."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

from pypdf import PdfReader

from app.ingest.models import PageText

_WS_RUN = re.compile(r"[ \t]+")
_NEWLINE_RUN = re.compile(r"\n{3,}")


def normalize(text: str) -> str:
    """Collapse runs of horizontal whitespace and trim excessive blank lines.

    Vertical structure (paragraph breaks) is preserved because the sectioner uses it.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _WS_RUN.sub(" ", text)
    text = _NEWLINE_RUN.sub("\n\n", text)
    return text.strip()


def parse_pdf(path: Path) -> list[PageText]:
    """Extract one PageText per PDF page.

    Page numbers are 1-indexed. Empty pages are kept so page numbers line up.
    """
    reader = PdfReader(str(path))
    pages: list[PageText] = []
    for idx, page in enumerate(reader.pages, start=1):
        raw = page.extract_text() or ""
        pages.append(PageText(page=idx, text=normalize(raw)))
    return pages


def iter_pdf(path: Path) -> Iterable[PageText]:
    """Streaming variant of parse_pdf for large PDFs."""
    reader = PdfReader(str(path))
    for idx, page in enumerate(reader.pages, start=1):
        raw = page.extract_text() or ""
        yield PageText(page=idx, text=normalize(raw))
