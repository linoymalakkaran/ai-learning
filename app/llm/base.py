"""LLM client Protocol and shared dataclasses."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class TaggedContext:
    """A retrieved chunk paired with the tag the LLM is allowed to cite."""

    tag: str
    page: int
    section: str
    text: str


@dataclass(frozen=True)
class AnswerRequest:
    question: str
    grade_level: str
    contexts: list[TaggedContext]


@dataclass(frozen=True)
class AnswerResult:
    answer: str
    cited_tags: list[str]
    raw_text: str


class LLMClient(Protocol):
    name: str

    def generate(self, request: AnswerRequest) -> AnswerResult: ...
