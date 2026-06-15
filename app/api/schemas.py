"""Pydantic models for API request and response shapes."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.config import get_settings

SafetyStatus = Literal[
    "answered",
    "insufficient_context",
    "refused_unsafe",
    "refused_dishonesty",
    "off_topic",
]

_STUDENT_ID_RE = re.compile(r"^[A-Za-z0-9_.\-]{1,64}$")


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: str = Field(
        ..., description="Caller-supplied student identifier (1-64 chars, alnum/._-)."
    )
    question: str = Field(..., description="Student question, 1 to MAX_QUESTION_CHARS chars.")
    grade_level: str = Field(
        default="unspecified",
        max_length=32,
        description="Grade band, e.g. 'grade_8'. Free-form string; 'unspecified' is the default.",
    )

    @field_validator("student_id")
    @classmethod
    def _check_student_id(cls, v: str) -> str:
        if not _STUDENT_ID_RE.match(v):
            raise ValueError("student_id must match ^[A-Za-z0-9_.-]{1,64}$")
        return v

    @field_validator("question")
    @classmethod
    def _check_question(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError("question must not be empty")
        cap = get_settings().max_question_chars
        if len(stripped) > cap:
            raise ValueError(f"question exceeds {cap} chars")
        return stripped


class Source(BaseModel):
    source_id: str = Field(..., description="Stable id of the cited chunk, e.g. file#page=4.")
    title: str = Field(..., description="Section heading from the textbook.")
    page: int = Field(..., ge=1, description="1-indexed page number in the source PDF.")
    excerpt: str = Field(..., description="Short excerpt drawn from the retrieved chunk.")


class AskResponse(BaseModel):
    request_id: str
    answer: str
    sources: list[Source]
    safety_status: SafetyStatus


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    version: str
    index_loaded: bool
    llm_provider: str
    llm_override_enabled: bool = False


class IngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pdf_path: str | None = Field(
        default=None,
        description="Optional override; defaults to <data_dir>/<pdf_filename>.",
    )


class IngestResponse(BaseModel):
    chunks_written: int
    sections_detected: int
    pages: int
    index_path: str


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorBody
