"""Character-based chunking with overlap.

Token-aware chunking would need a tokenizer dependency. For an algebra textbook
of ~31 pages, character chunking with ~2200 chars and 350-char overlap is
sufficient and deterministic. Chunks do not cross section boundaries.
"""
from __future__ import annotations

import hashlib
from typing import Sequence

from app.ingest.models import Chunk, PageText, Section
from app.ingest.sectioner import section_for_page

DEFAULT_CHUNK_CHARS = 2200
DEFAULT_OVERLAP_CHARS = 350
MIN_CHUNK_CHARS = 120


def _chunk_id(source_file: str, page: int, char_start: int) -> str:
    raw = f"{source_file}|{page}|{char_start}".encode()
    return hashlib.sha1(raw).hexdigest()[:16]


def chunk_pages(
    pages: Sequence[PageText],
    sections: Sequence[Section],
    source_file: str,
    chunk_chars: int = DEFAULT_CHUNK_CHARS,
    overlap_chars: int = DEFAULT_OVERLAP_CHARS,
) -> list[Chunk]:
    """Slice each page's text into overlapping windows.

    Each window stays within a single page (and therefore a single section).
    This keeps page numbers and section titles trivially correct on every chunk.
    """
    chunks: list[Chunk] = []
    step = max(chunk_chars - overlap_chars, 1)

    for page in pages:
        text = page.text
        if len(text) < MIN_CHUNK_CHARS:
            if text:
                chunks.append(
                    Chunk(
                        id=_chunk_id(source_file, page.page, 0),
                        source_file=source_file,
                        page=page.page,
                        section=section_for_page(sections, page.page),
                        text=text,
                        char_start=0,
                        char_end=len(text),
                    )
                )
            continue

        start = 0
        while start < len(text):
            end = min(start + chunk_chars, len(text))
            window = text[start:end].strip()
            if len(window) >= MIN_CHUNK_CHARS or start == 0:
                chunks.append(
                    Chunk(
                        id=_chunk_id(source_file, page.page, start),
                        source_file=source_file,
                        page=page.page,
                        section=section_for_page(sections, page.page),
                        text=window,
                        char_start=start,
                        char_end=end,
                    )
                )
            if end >= len(text):
                break
            start += step

    return chunks
