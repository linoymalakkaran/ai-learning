from __future__ import annotations

from app.llm.base import TaggedContext
from app.services.citation_validator import build_sources, first_sentence_excerpt


def _ctx(tag: str, page: int, section: str, text: str) -> TaggedContext:
    return TaggedContext(tag=tag, page=page, section=section, text=text)


def test_build_sources_keeps_only_known_tags() -> None:
    contexts = [
        _ctx("S1", 4, "Solving Equations", "Add 7 to both sides. Then divide by 4."),
        _ctx("S2", 2, "Simplifying Expressions", "PEMDAS gives the order of operations."),
    ]
    sources = build_sources(["S1", "S99", "S2"], contexts, "algebra.pdf")
    assert [s.source_id for s in sources] == [
        "algebra.pdf#page=4",
        "algebra.pdf#page=2",
    ]


def test_build_sources_drops_duplicates() -> None:
    contexts = [_ctx("S1", 4, "Solving Equations", "Add 7 to both sides.")]
    sources = build_sources(["S1", "S1"], contexts, "algebra.pdf")
    assert len(sources) == 1
    assert sources[0].title == "Solving Equations"


def test_first_sentence_excerpt_truncates() -> None:
    text = "x" * 500
    out = first_sentence_excerpt(text)
    assert len(out) <= 243
    assert out.endswith("...")


def test_first_sentence_excerpt_short_returns_full() -> None:
    text = "Solve 4x = 28. Divide by 4."
    assert first_sentence_excerpt(text) == "Solve 4x = 28."
