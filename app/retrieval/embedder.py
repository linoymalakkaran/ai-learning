"""Optional embedder interface. Default implementation is a no-op.

Real local embeddings can be added by implementing the Embedder Protocol with
sentence-transformers, behind the `EMBEDDING_PROVIDER=local` config.
"""
from __future__ import annotations

from typing import Protocol, Sequence


class Embedder(Protocol):
    dim: int

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class NoOpEmbedder:
    """Sentinel embedder used when embeddings are disabled."""

    dim = 0

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [[] for _ in texts]
