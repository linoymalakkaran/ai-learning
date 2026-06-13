from __future__ import annotations

from app.ingest.chunker import chunk_pages
from app.ingest.models import PageText, Section


def test_chunker_keeps_section_metadata() -> None:
    pages = [PageText(page=4, text="x" * 5000)]
    sections = [Section(title="Solving Equations", start_page=4, end_page=4)]
    chunks = chunk_pages(pages, sections, source_file="algebra.pdf")
    assert chunks, "expected at least one chunk"
    for c in chunks:
        assert c.section == "Solving Equations"
        assert c.page == 4
        assert c.source_file == "algebra.pdf"


def test_chunker_short_page_produces_single_chunk() -> None:
    pages = [PageText(page=2, text="Short page text")]
    sections = [Section(title="Simplifying Expressions", start_page=2, end_page=2)]
    chunks = chunk_pages(pages, sections, source_file="algebra.pdf")
    assert len(chunks) == 1
    assert chunks[0].text == "Short page text"


def test_chunker_skips_empty_pages() -> None:
    pages = [PageText(page=3, text="")]
    sections = [Section(title="Problem Solving", start_page=3, end_page=3)]
    assert chunk_pages(pages, sections, source_file="algebra.pdf") == []
