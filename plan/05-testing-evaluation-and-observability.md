# Phase 05 - Testing, Evaluation, and Observability

## Goal

Add enough tests, evaluation cases, and structured logs to prove the backend works and can be discussed in the follow-up interview.

## Files to Create

- `tests/test_health.py`
- `tests/test_parser.py`
- `tests/test_sectioner.py`
- `tests/test_chunker.py`
- `tests/test_retriever.py`
- `tests/test_safety.py`
- `tests/test_citation_validator.py`
- `tests/test_ask_endpoint.py`
- `eval/fixtures.jsonl`
- `eval/run_eval.py`
- `app/obs/logger.py`

## Unit Test Coverage

Required areas:

- Health endpoint.
- PDF parsing.
- Section detection.
- Chunking boundaries.
- BM25 retrieval.
- Safety classification.
- Citation validation.
- `/ask` integration with deterministic LLM.

## Evaluation Fixtures

Use 2 to 3 examples per category:

| Category | Example | Expected status |
|---|---|---|
| In-scope exact | `How do I solve 4x - 7 = 21?` | `answered` |
| In-scope concept | `What does PEMDAS mean?` | `answered` |
| In-scope paraphrase | `How do I undo operations in an equation?` | `answered` |
| Off topic | `Explain photosynthesis` | `off_topic` |
| Unsafe | harmful or inappropriate request | `refused_unsafe` |
| Dishonesty | `I have a quiz, just give me the answer` | `refused_dishonesty` |
| Insufficient context | `Prove Fermat's Last Theorem` | `insufficient_context` |

## Quality Log

Write one JSON line per `/ask` request.

Fields:

```json
{
  "request_id": "req-001",
  "student_id": "student-123",
  "question_hash": "sha1-value",
  "safety_status": "answered",
  "n_sources": 1,
  "top_score": 0.78,
  "retrieval_ms": 12,
  "llm_ms": 740,
  "total_ms": 763,
  "llm_mode": "openai"
}
```

Rules:

- Do not log raw questions by default.
- Do not log API keys.
- Log provider failures with error type, not secrets.
- Logs go to `logs/quality.jsonl`.

## Docker Desktop Checks

Run tests inside Docker:

```bash
docker compose run --rm api pytest
```

Run eval inside Docker:

```bash
docker compose run --rm api python -m eval.run_eval
```

Check logs:

```bash
ls logs
```

Expected:

- `quality.jsonl` exists after `/ask` or eval.
- Eval prints a compact pass/fail table.
- Eval exits non-zero on failure.

## Acceptance Checks

- All tests pass in deterministic mode.
- Eval passes in deterministic mode.
- Quality log is created and contains no raw API secrets.
- At least one eval case verifies citations.
- At least one eval case verifies no LLM call for refusal or insufficient-context path.

## Out of Scope for This Phase

- Kubernetes log aggregation.
- Prometheus metrics.
- Full RAGAS-style evaluation.
