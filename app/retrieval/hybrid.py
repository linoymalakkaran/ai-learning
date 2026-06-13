"""Hybrid retriever placeholder. With EMBEDDING_PROVIDER=none this delegates to BM25."""
from __future__ import annotations

from app.retrieval.bm25 import BM25Retriever
from app.retrieval.models import RetrievalResult


class HybridRetriever:
    def __init__(self, bm25: BM25Retriever) -> None:
        self._bm25 = bm25

    def search(self, query: str, top_k: int) -> list[RetrievalResult]:
        return self._bm25.search(query, top_k)
