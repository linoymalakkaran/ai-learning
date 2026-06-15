"""End-to-end /ask orchestration."""
from __future__ import annotations

import logging
import time
from functools import lru_cache

from app.api.schemas import AskResponse, SafetyStatus, Source
from app.config import Settings
from app.llm.base import AnswerRequest, AnswerResult, LLMClient, TaggedContext
from app.llm.deterministic import DeterministicClient
from app.llm.openai_client import AzureOpenAIResponsesClient, LLMProviderError
from app.obs.logger import log_quality
from app.retrieval.bm25 import BM25Retriever
from app.retrieval.models import RetrievalResult
from app.safety.classifier import Intent, classify
from app.safety.refusals import (
    DISHONESTY_MESSAGE,
    INSUFFICIENT_CONTEXT_MESSAGE,
    OFF_TOPIC_MESSAGE,
    UNSAFE_MESSAGE,
)
from app.services.citation_validator import build_sources, first_sentence_excerpt

logger = logging.getLogger("app.services.ask")


@lru_cache(maxsize=1)
def _load_retriever(chunks_path: str, bm25_path: str) -> BM25Retriever:
    from pathlib import Path
    return BM25Retriever.load(Path(chunks_path), Path(bm25_path))


def build_llm(settings: Settings, provider_override: str | None = None) -> LLMClient:
    provider = provider_override or settings.llm_provider
    if provider == "deterministic":
        return DeterministicClient()
    if provider == "azure_openai":
        return AzureOpenAIResponsesClient(
            endpoint=settings.azure_openai_endpoint or "",
            api_key=settings.azure_openai_api_key or "",
            model=settings.azure_openai_model,
        )
    raise ValueError(f"unsupported LLM_PROVIDER: {provider}")


class AskService:
    def __init__(self, settings: Settings, retriever: BM25Retriever, llm: LLMClient) -> None:
        self._settings = settings
        self._retriever = retriever
        self._llm = llm

    @classmethod
    def from_settings(
        cls, settings: Settings, llm_override: str | None = None
    ) -> "AskService":
        retriever = _load_retriever(str(settings.chunks_path), str(settings.bm25_path))
        llm = build_llm(settings, provider_override=llm_override)
        return cls(settings=settings, retriever=retriever, llm=llm)

    def answer(
        self,
        student_id: str,
        question: str,
        grade_level: str,
        request_id: str,
    ) -> AskResponse:
        t0 = time.perf_counter()

        intent: Intent = classify(question)
        if intent != "in_scope":
            response = self._refusal_response(request_id, intent)
            log_quality(
                self._settings.quality_log_path,
                request_id=request_id,
                student_id=student_id,
                question=question,
                safety_status=response.safety_status,
                n_sources=len(response.sources),
                top_score=0.0,
                retrieval_ms=0,
                llm_ms=0,
                total_ms=int((time.perf_counter() - t0) * 1000),
                llm_mode="skipped",
            )
            return response

        t_retr_start = time.perf_counter()
        results: list[RetrievalResult] = self._retriever.search(
            question, self._settings.retrieval_top_k
        )
        coverage = self._retriever.query_coverage(question)
        retrieval_ms = int((time.perf_counter() - t_retr_start) * 1000)

        top_score = results[0].score if results else 0.0
        insufficient = (
            not results
            or top_score < self._settings.retrieval_min_score
            or coverage < self._settings.retrieval_min_coverage
        )
        if insufficient:
            response = self._insufficient_context_response(request_id)
            log_quality(
                self._settings.quality_log_path,
                request_id=request_id,
                student_id=student_id,
                question=question,
                safety_status=response.safety_status,
                n_sources=0,
                top_score=top_score,
                retrieval_ms=retrieval_ms,
                llm_ms=0,
                total_ms=int((time.perf_counter() - t0) * 1000),
                llm_mode="skipped",
                coverage=round(coverage, 3),
            )
            return response

        contexts = self._build_contexts(results)
        answer_req = AnswerRequest(
            question=question, grade_level=grade_level, contexts=contexts
        )

        t_llm_start = time.perf_counter()
        try:
            result: AnswerResult = self._llm.generate(answer_req)
        except LLMProviderError as exc:
            logger.error("llm_provider_error request_id=%s err=%s", request_id, exc)
            response = self._insufficient_context_response(request_id)
            log_quality(
                self._settings.quality_log_path,
                request_id=request_id,
                student_id=student_id,
                question=question,
                safety_status=response.safety_status,
                n_sources=0,
                top_score=top_score,
                retrieval_ms=retrieval_ms,
                llm_ms=int((time.perf_counter() - t_llm_start) * 1000),
                total_ms=int((time.perf_counter() - t0) * 1000),
                llm_mode=self._llm.name,
                error="llm_provider_error",
            )
            return response
        llm_ms = int((time.perf_counter() - t_llm_start) * 1000)

        sources: list[Source] = build_sources(
            cited_tags=result.cited_tags,
            contexts=contexts,
            source_file=results[0].chunk.source_file,
        )

        if not sources:
            response = self._insufficient_context_response(request_id)
            log_quality(
                self._settings.quality_log_path,
                request_id=request_id,
                student_id=student_id,
                question=question,
                safety_status=response.safety_status,
                n_sources=0,
                top_score=top_score,
                retrieval_ms=retrieval_ms,
                llm_ms=llm_ms,
                total_ms=int((time.perf_counter() - t0) * 1000),
                llm_mode=self._llm.name,
                note="no_valid_citation",
            )
            return response

        response = AskResponse(
            request_id=request_id,
            answer=result.answer.strip(),
            sources=sources,
            safety_status="answered",
        )
        log_quality(
            self._settings.quality_log_path,
            request_id=request_id,
            student_id=student_id,
            question=question,
            safety_status="answered",
            n_sources=len(sources),
            top_score=top_score,
            retrieval_ms=retrieval_ms,
            llm_ms=llm_ms,
            total_ms=int((time.perf_counter() - t0) * 1000),
            llm_mode=self._llm.name,
        )
        return response

    def _build_contexts(self, results: list[RetrievalResult]) -> list[TaggedContext]:
        budget = self._settings.max_context_chars
        contexts: list[TaggedContext] = []
        used = 0
        for i, r in enumerate(results, start=1):
            text = r.chunk.text
            if used + len(text) > budget and contexts:
                break
            contexts.append(
                TaggedContext(
                    tag=f"S{i}",
                    page=r.chunk.page,
                    section=r.chunk.section,
                    text=text,
                )
            )
            used += len(text)
        return contexts

    def _refusal_response(self, request_id: str, intent: Intent) -> AskResponse:
        mapping: dict[Intent, tuple[SafetyStatus, str]] = {
            "unsafe": ("refused_unsafe", UNSAFE_MESSAGE),
            "dishonesty": ("refused_dishonesty", DISHONESTY_MESSAGE),
            "off_topic": ("off_topic", OFF_TOPIC_MESSAGE),
            "in_scope": ("answered", ""),
        }
        status, message = mapping[intent]
        return AskResponse(
            request_id=request_id,
            answer=message,
            sources=[],
            safety_status=status,
        )

    def _insufficient_context_response(self, request_id: str) -> AskResponse:
        return AskResponse(
            request_id=request_id,
            answer=INSUFFICIENT_CONTEXT_MESSAGE,
            sources=[],
            safety_status="insufficient_context",
        )


__all__ = ["AskService", "build_llm", "first_sentence_excerpt"]
