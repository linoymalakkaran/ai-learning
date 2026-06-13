from __future__ import annotations

from app.ingest.models import PageText
from app.ingest.sectioner import detect_sections, section_for_page


def _page(n: int, text: str) -> PageText:
    return PageText(page=n, text=text)


def test_detect_sections_uses_known_titles() -> None:
    pages = [
        _page(1, "Table of Contents\nSolving Equations\nQuadratics"),
        _page(2, "Simplifying Expressions\nSome intro text"),
        _page(4, "Solving Equations\nIsolate the variable."),
        _page(20, "Quadratics\nUse the quadratic formula."),
    ]
    sections = detect_sections(pages)

    titles = [s.title for s in sections]
    assert "Simplifying Expressions" in titles
    assert "Solving Equations" in titles
    assert "Quadratics" in titles


def test_section_for_page_falls_through_to_unsectioned() -> None:
    pages = [_page(1, "TOC"), _page(2, "Solving Equations\nstuff")]
    sections = detect_sections(pages)
    assert section_for_page(sections, 99) == "Unsectioned"


def test_detect_sections_returns_empty_for_no_pages() -> None:
    assert detect_sections([]) == []
