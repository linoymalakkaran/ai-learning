"""Deterministic LLM client used by tests and as the default mode.

Produces a stable, structured answer from the supplied contexts without
contacting any external service. Always emits a citation tag for the
top-ranked context so the citation validator sees a valid reference.
"""
from __future__ import annotations

import re

from app.llm.base import AnswerRequest, AnswerResult

_TAG_RE = re.compile(r"\[(S\d+)\]")


class DeterministicClient:
    name = "deterministic"

    def generate(self, request: AnswerRequest) -> AnswerResult:
        if not request.contexts:
            text = "The textbook does not cover this."
            return AnswerResult(answer=text, cited_tags=[], raw_text=text)

        top = request.contexts[0]
        snippet = " ".join(top.text.split())[:240]
        body = (
            f"Based on the textbook section '{top.section}' (page {top.page}), "
            f"here is what applies to your question: {snippet} "
            f"This explains the method you can follow step by step. [{top.tag}]"
        )
        cited = _TAG_RE.findall(body)
        return AnswerResult(answer=body, cited_tags=cited, raw_text=body)
