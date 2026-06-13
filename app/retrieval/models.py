"""Retrieval result model and Retriever Protocol."""
from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, ConfigDict

from app.ingest.models import Chunk


class RetrievalResult(BaseModel):
    model_config = ConfigDict(frozen=True)
    chunk: Chunk
    score: float
    rank: int


class Retriever(Protocol):
    def search(self, query: str, top_k: int) -> list[RetrievalResult]: ...
