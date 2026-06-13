from __future__ import annotations

from app.ingest.models import PageText
from app.ingest.sectioner import detect_sections, section_for_page


def _page(n: int, text: str) -> PageText:
    return PageText(page=n, text=text)


def test_detect_sections_uses_known_titles() -> None:
    # TOC entries on page 1 must be ignored (they use a "1. " numbered prefix).
    pages = [
        _page(
            1,
            "Table of Contents\n1.  Solving Equations\n2.  Quadratics\n\nSimplifying Expressions\nIntro text",
        ),
        _page(2, "More simplifying material"),
        _page(4, "Solving Equations\nIsolate the variable."),
        _page(20, "Quadratics\nUse the quadratic formula."),
    ]
    sections = detect_sections(pages)

    titles = [s.title for s in sections]
    assert titles == ["Simplifying Expressions", "Solving Equations", "Quadratics"]
    simplifying = sections[0]
    assert simplifying.start_page == 1
    assert simplifying.end_page == 3


def test_section_for_page_falls_through_to_unsectioned() -> None:
    pages = [_page(1, "TOC\n1. Solving Equations"), _page(2, "Solving Equations\nstuff")]
    sections = detect_sections(pages)
    assert section_for_page(sections, 99) == "Unsectioned"


def test_detect_sections_returns_empty_for_no_pages() -> None:
    assert detect_sections([]) == []
