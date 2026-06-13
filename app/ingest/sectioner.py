"""Section detection for the algebra textbook.

The TOC sits on page 1. We use a fixed list of known sections as anchors and
locate the first page where each section's heading appears verbatim. Anything
before the first detected section is bucketed as "Front Matter".
"""
from __future__ import annotations

import re
from typing import Sequence

from app.ingest.models import PageText, Section

KNOWN_SECTIONS: tuple[str, ...] = (
    "Simplifying Expressions",
    "Solving Equations",
    "Problem Solving",
    "Inequalities",
    "Absolute Values",
    "Linear Equations",
    "Systems of Equations",
    "Laws of Exponents",
    "Quadratics",
    "Rationals",
    "Radicals",
)

_HEADING_FLAGS = re.IGNORECASE | re.MULTILINE


def _heading_pattern(title: str) -> re.Pattern[str]:
    return re.compile(rf"(?:^|\n)\s*{re.escape(title)}\s*(?:\n|$)", _HEADING_FLAGS)


def detect_sections(
    pages: Sequence[PageText],
    known: Sequence[str] = KNOWN_SECTIONS,
) -> list[Section]:
    """Return ordered sections with start/end page numbers.

    Algorithm:
    1. For each known section, find the first page (skipping the TOC on page 1)
       whose text contains the heading as a standalone line.
    2. Sort by start page.
    3. Each section ends one page before the next section starts; the last
       section ends on the final page.
    """
    if not pages:
        return []

    last_page = pages[-1].page
    starts: list[tuple[int, str]] = []

    for title in known:
        pat = _heading_pattern(title)
        for page in pages:
            if page.page == 1:
                continue
            if pat.search(page.text):
                starts.append((page.page, title))
                break

    starts.sort(key=lambda x: x[0])

    sections: list[Section] = []
    if starts and starts[0][0] > 1:
        sections.append(Section(title="Front Matter", start_page=1, end_page=starts[0][0] - 1))

    for i, (start_page, title) in enumerate(starts):
        end_page = starts[i + 1][0] - 1 if i + 1 < len(starts) else last_page
        sections.append(Section(title=title, start_page=start_page, end_page=end_page))

    return sections


def section_for_page(sections: Sequence[Section], page_number: int) -> str:
    for section in sections:
        if section.start_page <= page_number <= section.end_page:
            return section.title
    return "Unsectioned"
