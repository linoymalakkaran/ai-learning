"""Structured JSONL quality logger.

Never logs raw questions or API keys. The question is recorded as its sha1
hash so we can correlate without leaking PII.
"""
from __future__ import annotations

import hashlib
import json
import logging
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger("app.obs")

_LOCK = threading.Lock()


def _hash_question(question: str) -> str:
    normalized = " ".join(question.lower().split())
    return "sha1:" + hashlib.sha1(normalized.encode("utf-8")).hexdigest()


def log_quality(
    path: Path,
    *,
    request_id: str,
    student_id: str,
    question: str,
    safety_status: str,
    n_sources: int,
    top_score: float,
    retrieval_ms: int,
    llm_ms: int,
    total_ms: int,
    llm_mode: str,
    **extra: Any,
) -> None:
    record: dict[str, Any] = {
        "ts": datetime.now(tz=timezone.utc).isoformat(),
        "request_id": request_id,
        "student_id": student_id,
        "question_hash": _hash_question(question),
        "safety_status": safety_status,
        "n_sources": n_sources,
        "top_score": round(top_score, 4),
        "retrieval_ms": retrieval_ms,
        "llm_ms": llm_ms,
        "total_ms": total_ms,
        "llm_mode": llm_mode,
    }
    for k, v in extra.items():
        if k not in record:
            record[k] = v

    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False)
    try:
        with _LOCK, path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError as exc:
        logger.warning("quality_log_write_failed err=%s", exc)
