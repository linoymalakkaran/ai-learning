"""Application configuration loaded from environment variables."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

LLMProvider = Literal["deterministic", "azure_openai"]
EmbeddingProvider = Literal["none", "local"]
AppEnv = Literal["local", "test", "docker", "kubernetes"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: AppEnv = "local"

    data_dir: Path = Field(default=Path("docs"))
    index_dir: Path = Field(default=Path("index"))
    log_dir: Path = Field(default=Path("logs"))

    llm_provider: LLMProvider = "deterministic"

    azure_openai_endpoint: str | None = None
    azure_openai_api_key: str | None = None
    azure_openai_model: str = "gpt-5.2-codex"

    # Dev-only toggle: when true, /ask accepts an `X-Llm-Provider` header that overrides
    # `llm_provider` for the duration of that single request. Off by default.
    enable_llm_override: bool = False

    embedding_provider: EmbeddingProvider = "none"
    retrieval_top_k: int = 5
    retrieval_min_score: float = 4.0
    retrieval_min_coverage: float = 0.5
    max_context_chars: int = 6000
    max_question_chars: int = 2000

    pdf_filename: str = "A Quick Algebra Review.pdf"

    @property
    def chunks_path(self) -> Path:
        return self.index_dir / "chunks.jsonl"

    @property
    def bm25_path(self) -> Path:
        return self.index_dir / "bm25.pkl"

    @property
    def quality_log_path(self) -> Path:
        return self.log_dir / "quality.jsonl"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
