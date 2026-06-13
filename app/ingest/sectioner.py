"""Section detection for the algebra textbook.

The TOC sits on page 1. Each known section is matched against one or more
heading aliases (the canonical TOC name plus any longer variant that actually
appears at the start of the section). To avoid matching the TOC entries on
page 1 (e.g. `1.  Simplifying Expressions`), the heading must NOT be preceded
by a numbered-list pattern.
"""
from __future__ import annotations

import re
from typing import Mapping, Sequence

from app.ingest.models import PageText, Section

# Canonical title -> ordered list of headings to search for in page text.
# The first alias that matches wins; the canonical key is kept as the title.
KNOWN_SECTION_ALIASES: dict[str, tuple[str, ...]] = {
    "Simplifying Expressions": ("Simplifying Expressions",),
    "Solving Equations": ("Solving Equations",),
    "Problem Solving": ("Problem Solving",),
    "Inequalities": ("Inequalities",),
    "Absolute Values": ("Absolute Values",),
    "Linear Equations": ("Linear Equations",),
    "Systems of Equations": ("Systems of Equations",),
    "Laws of Exponents": ("Laws of Exponents",),
    "Quadratics": ("Quadratics",),
    "Rationals": ("Rational Expressions", "Rationals"),
    "Radicals": ("Radical Expressions", "Radicals"),
}

KNOWN_SECTIONS: tuple[str, ...] = tuple(KNOWN_SECTION_ALIASES.keys())

_HEADING_FLAGS = re.IGNORECASE | re.MULTILINE


def _heading_pattern(title: str) -> re.Pattern[str]:
    # Require the heading to start a line and NOT be preceded by `<digit>.  ` (a TOC entry).
    return re.compile(
        rf"(?:^|\n)(?!\d+\.\s){re.escape(title)}\s*(?:\n|$)",
        _HEADING_FLAGS,
    )


def detect_sections(
    pages: Sequence[PageText],
    aliases: Mapping[str, Sequence[str]] = KNOWN_SECTION_ALIASES,
) -> list[Section]:
    """Return ordered sections with start/end page numbers.

    Algorithm:
    1. For each canonical section, try each alias in order. Use the first page
       whose text contains the alias as a standalone heading (not a TOC entry).
    2. Sort by start page.
    3. Each section ends one page before the next; the last section ends on the
       final page.
    """
    if not pages:
        return []

    last_page = pages[-1].page
    starts: list[tuple[int, str]] = []

    for canonical, options in aliases.items():
        for alias in options:
            pat = _heading_pattern(alias)
            matched_page: int | None = None
            for page in pages:
                if pat.search(page.text):
                    matched_page = page.page
                    break
            if matched_page is not None:
                starts.append((matched_page, canonical))
                break

    starts.sort(key=lambda x: x[0])

    sections: list[Section] = []
    if starts and starts[0][0] > 1:
        sections.append(Section(title="Front Matter", start_page=1, end_page=starts[0][0] - 1))

    for i, (start_page, title) in enumerate(starts):
        next_start = starts[i + 1][0] if i + 1 < len(starts) else last_page + 1
        end_page = max(next_start - 1, start_page)
        sections.append(Section(title=title, start_page=start_page, end_page=end_page))

    return sections


def section_for_page(sections: Sequence[Section], page_number: int) -> str:
    for section in sections:
        if section.start_page <= page_number <= section.end_page:
            return section.title
    return "Unsectioned"
