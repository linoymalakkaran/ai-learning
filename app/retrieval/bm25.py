"""BM25 retriever over the ingested chunks.

Tokenization is intentionally simple and deterministic. We preserve algebra
tokens like `4x`, `=`, `-`, and digits so the score reflects exact matches.
"""
from __future__ import annotations

import logging
import pickle
import re
from pathlib import Path
from typing import Sequence

from rank_bm25 import BM25Okapi

from app.ingest.models import Chunk
from app.retrieval.models import RetrievalResult
from app.retrieval.store import read_chunks

logger = logging.getLogger("app.retrieval.bm25")

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[a-zA-Z]+)?|[+\-*/=<>^()]")


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if t]


def build_bm25_index(chunks: Sequence[Chunk], path: Path) -> None:
    if not chunks:
        raise ValueError("cannot build BM25 index on empty chunk list")
    corpus = [tokenize(c.text) for c in chunks]
    bm25 = BM25Okapi(corpus)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as f:
        pickle.dump({"bm25": bm25, "chunk_ids": [c.id for c in chunks]}, f)
    logger.info("bm25_built chunks=%d path=%s", len(chunks), path)


class BM25Retriever:
    """In-memory BM25 retriever backed by a pickled index."""

    def __init__(self, chunks: Sequence[Chunk], bm25: BM25Okapi) -> None:
        self._chunks_by_id = {c.id: c for c in chunks}
        self._chunk_order = list(chunks)
        self._bm25 = bm25

    @classmethod
    def load(cls, chunks_path: Path, bm25_path: Path) -> "BM25Retriever":
        chunks = read_chunks(chunks_path)
        if not chunks:
            raise FileNotFoundError(f"no chunks at {chunks_path} - run ingestion first")
        if not bm25_path.exists():
            bm25 = BM25Okapi([tokenize(c.text) for c in chunks])
        else:
            with bm25_path.open("rb") as f:
                payload = pickle.load(f)
            bm25 = payload["bm25"]
        return cls(chunks=chunks, bm25=bm25)

    def search(self, query: str, top_k: int) -> list[RetrievalResult]:
        if not query.strip():
            return []
        tokens = tokenize(query)
        if not tokens:
            return []
        scores = self._bm25.get_scores(tokens)
        if scores.max() <= 0:
            return []

        normalized = scores / scores.max()
        ranked_idx = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]

        results: list[RetrievalResult] = []
        for rank, idx in enumerate(ranked_idx, start=1):
            if scores[idx] <= 0:
                continue
            results.append(
                RetrievalResult(
                    chunk=self._chunk_order[idx],
                    score=float(normalized[idx]),
                    rank=rank,
                )
            )
        return results
