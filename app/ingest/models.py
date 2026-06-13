"""Data models for the ingestion pipeline."""
from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field


class PageText(BaseModel):
    model_config = ConfigDict(frozen=True)
    page: int = Field(..., ge=1)
    text: str


class Section(BaseModel):
    model_config = ConfigDict(frozen=True)
    title: str
    start_page: int = Field(..., ge=1)
    end_page: int = Field(..., ge=1)


class Chunk(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    source_file: str
    page: int = Field(..., ge=1)
    section: str
    text: str
    char_start: int = Field(..., ge=0)
    char_end: int = Field(..., ge=0)


@dataclass(frozen=True)
class IngestionReport:
    pages: int
    sections_detected: int
    chunks_written: int
