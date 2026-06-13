from __future__ import annotations

from app.config import Settings
from app.retrieval.bm25 import BM25Retriever


def test_bm25_finds_solving_equations(tiny_index: Settings) -> None:
    retriever = BM25Retriever.load(tiny_index.chunks_path, tiny_index.bm25_path)
    results = retriever.search("How do I solve 4x - 7 = 21?", top_k=3)
    assert results, "expected at least one hit"
    assert results[0].chunk.section == "Solving Equations"
    assert results[0].chunk.page == 4


def test_bm25_finds_pemdas(tiny_index: Settings) -> None:
    retriever = BM25Retriever.load(tiny_index.chunks_path, tiny_index.bm25_path)
    results = retriever.search("What is PEMDAS?", top_k=3)
    assert results
    assert results[0].chunk.section == "Simplifying Expressions"


def test_bm25_returns_empty_on_blank_query(tiny_index: Settings) -> None:
    retriever = BM25Retriever.load(tiny_index.chunks_path, tiny_index.bm25_path)
    assert retriever.search("", top_k=3) == []
