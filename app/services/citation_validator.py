"""Citation validation: enforce [S1] tag policy and build the public Source list."""
from __future__ import annotations

import re

from app.api.schemas import Source
from app.llm.base import TaggedContext

_EXCERPT_CAP = 240
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def first_sentence_excerpt(text: str) -> str:
    text = " ".join(text.split())
    if not text:
        return ""
    parts = _SENTENCE_END.split(text, maxsplit=1)
    head = parts[0] if parts else text
    if len(head) <= _EXCERPT_CAP:
        return head
    cut = head[:_EXCERPT_CAP]
    space = cut.rfind(" ")
    if space > 0:
        cut = cut[:space]
    return cut.rstrip(",;: ") + "..."


def build_sources(
    cited_tags: list[str],
    contexts: list[TaggedContext],
    source_file: str,
) -> list[Source]:
    """Build the public Source list from validated tags only.

    Unknown tags are ignored. The order matches the order of first citation.
    Duplicates are collapsed to one entry.
    """
    ctx_by_tag = {c.tag: c for c in contexts}
    seen: set[str] = set()
    sources: list[Source] = []
    for tag in cited_tags:
        if tag in seen or tag not in ctx_by_tag:
            continue
        seen.add(tag)
        ctx = ctx_by_tag[tag]
        sources.append(
            Source(
                source_id=f"{source_file}#page={ctx.page}",
                title=ctx.section or "Unsectioned",
                page=ctx.page,
                excerpt=first_sentence_excerpt(ctx.text),
            )
        )
    return sources
