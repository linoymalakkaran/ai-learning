"""Shared pytest fixtures."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.ingest.models import Chunk
from app.retrieval.bm25 import build_bm25_index
from app.retrieval.store import write_chunks


@pytest.fixture
def tmp_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("LLM_PROVIDER", "deterministic")
    monkeypatch.setenv("INDEX_DIR", str(tmp_path / "index"))
    monkeypatch.setenv("LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "docs"))
    monkeypatch.setenv("RETRIEVAL_MIN_SCORE", "0.5")
    monkeypatch.setenv("RETRIEVAL_MIN_COVERAGE", "0.3")
    get_settings.cache_clear()
    return get_settings()


def _build_tiny_index(settings: Settings) -> None:
    chunks = [
        Chunk(
            id="c1",
            source_file="A Quick Algebra Review.pdf",
            page=4,
            section="Solving Equations",
            text=(
                "To solve a linear equation like 4x - 7 = 21 you isolate the variable. "
                "Add 7 to both sides to get 4x = 28. Then divide both sides by 4 so x = 7."
            ),
            char_start=0,
            char_end=180,
        ),
        Chunk(
            id="c2",
            source_file="A Quick Algebra Review.pdf",
            page=2,
            section="Simplifying Expressions",
            text=(
                "The order of operations is summarized by PEMDAS: parentheses, exponents, "
                "multiplication and division, addition and subtraction."
            ),
            char_start=0,
            char_end=140,
        ),
        Chunk(
            id="c3",
            source_file="A Quick Algebra Review.pdf",
            page=20,
            section="Quadratics",
            text=(
                "A quadratic equation has the form ax^2 + bx + c = 0. The quadratic formula "
                "gives the roots in terms of a, b, and c."
            ),
            char_start=0,
            char_end=140,
        ),
    ]
    settings.index_dir.mkdir(parents=True, exist_ok=True)
    write_chunks(settings.chunks_path, chunks)
    build_bm25_index(chunks, settings.bm25_path)


@pytest.fixture
def tiny_index(tmp_settings: Settings) -> Settings:
    _build_tiny_index(tmp_settings)
    return tmp_settings


@pytest.fixture
def client(tiny_index: Settings) -> TestClient:
    from app.main import create_app
    from app.services.ask_service import _load_retriever

    _load_retriever.cache_clear()
    return TestClient(create_app())


@pytest.fixture
def empty_index_client(tmp_settings: Settings) -> TestClient:
    from app.main import create_app
    from app.services.ask_service import _load_retriever

    _load_retriever.cache_clear()
    return TestClient(create_app())
