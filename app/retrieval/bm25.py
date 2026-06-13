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

# Common function words removed before coverage scoring. BM25 itself does not
# need a stopword list (IDF handles it), but we use this list only for the
# coverage signal that decides whether the query is even about the corpus.
_STOPWORDS: frozenset[str] = frozenset(
    """
    a an the of in on at by for to from with as is are was were be been being
    do does did how what when where who why which that this these those
    i you he she it we they me him her us them my your his its our their
    can could should would may might will shall and or but if then so than
    just please tell give find use using over under into out about
    """.split()
)


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if t]


def content_tokens(text: str) -> list[str]:
    return [t for t in tokenize(text) if t not in _STOPWORDS and len(t) > 1]


def build_bm25_index(chunks: Sequence[Chunk], path: Path) -> None:
    if not chunks:
        raise ValueError("cannot build BM25 index on empty chunk list")
    corpus = [tokenize(c.text) for c in chunks]
    bm25 = BM25Okapi(corpus)
    vocabulary: set[str] = set()
    for tokens in corpus:
        vocabulary.update(tokens)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as f:
        pickle.dump(
            {
                "bm25": bm25,
                "chunk_ids": [c.id for c in chunks],
                "vocabulary": vocabulary,
            },
            f,
        )
    logger.info("bm25_built chunks=%d vocab=%d path=%s", len(chunks), len(vocabulary), path)


class BM25Retriever:
    """In-memory BM25 retriever backed by a pickled index."""

    def __init__(
        self,
        chunks: Sequence[Chunk],
        bm25: BM25Okapi,
        vocabulary: set[str] | None = None,
    ) -> None:
        self._chunks_by_id = {c.id: c for c in chunks}
        self._chunk_order = list(chunks)
        self._bm25 = bm25
        if vocabulary is None:
            vocabulary = set()
            for c in chunks:
                vocabulary.update(tokenize(c.text))
        self._vocabulary = vocabulary

    @classmethod
    def load(cls, chunks_path: Path, bm25_path: Path) -> "BM25Retriever":
        chunks = read_chunks(chunks_path)
        if not chunks:
            raise FileNotFoundError(f"no chunks at {chunks_path} - run ingestion first")
        if not bm25_path.exists():
            bm25 = BM25Okapi([tokenize(c.text) for c in chunks])
            vocab = None
        else:
            with bm25_path.open("rb") as f:
                payload = pickle.load(f)
            bm25 = payload["bm25"]
            vocab = payload.get("vocabulary")
        return cls(chunks=chunks, bm25=bm25, vocabulary=vocab)

    def query_coverage(self, query: str) -> float:
        """Fraction of the query's content tokens that exist in the corpus vocabulary.

        Returns 0.0 if the query has no content tokens.
        """
        ctokens = content_tokens(query)
        if not ctokens:
            return 0.0
        in_vocab = sum(1 for t in set(ctokens) if t in self._vocabulary)
        return in_vocab / len(set(ctokens))

    def search(self, query: str, top_k: int) -> list[RetrievalResult]:
        if not query.strip():
            return []
        tokens = tokenize(query)
        if not tokens:
            return []
        scores = self._bm25.get_scores(tokens)
        if scores.max() <= 0:
            return []

        ranked_idx = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]

        results: list[RetrievalResult] = []
        for rank, idx in enumerate(ranked_idx, start=1):
            if scores[idx] <= 0:
                continue
            results.append(
                RetrievalResult(
                    chunk=self._chunk_order[idx],
                    score=float(scores[idx]),
                    rank=rank,
                )
            )
        return results
