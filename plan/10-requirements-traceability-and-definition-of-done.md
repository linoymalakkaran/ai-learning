# Phase 10 - Requirements Traceability and Definition of Done

## Goal

Prove that every assignment requirement is covered by a specific phase deliverable, document the time budget, and define the single cross-phase Definition of Done that the reviewer will use.

## 1. Requirements Traceability Matrix

Each row maps a requirement extracted verbatim from the assignment PDF to the phase that delivers it and the artifact that proves it.

### 1.1 Functional Behavior

| Assignment requirement | Phase | Artifact / verification |
|---|---|---|
| Ingest the PDF | 02 | `cli/ingest.py` + `app/ingest/pipeline.py`; `tests/unit/test_parser.py`, `test_sectioner.py`, `test_chunker.py` |
| Retrieve relevant context | 03 | `app/retrieval/bm25.py`, `app/retrieval/hybrid.py`; `tests/unit/test_retriever.py` |
| Answer questions using an LLM | 04 | `app/llm/*`, `app/services/ask_service.py`; `tests/integration/test_ask_endpoint.py` |
| Return source references with page + section heading | 02, 04 | `Source` schema in `app/api/schemas.py`; `tests/integration/test_ask_endpoint.py` asserts `page` and `title` |
| Handle unsupported, unsafe, dishonesty requests | 04 | `app/safety/classifier.py`, `app/safety/refusals.py`; `tests/unit/test_safety.py` |
| Log basic quality / evaluation signals | 05 | `app/obs/logger.py`; `logs/quality.jsonl` schema documented in Phase 05 |
| Include tests or evaluation script | 05 | `tests/`, `eval/run_eval.py`, `eval/fixtures.jsonl` |

### 1.2 Required APIs

| API | Phase | Spec source |
|---|---|---|
| `GET /health` | 01 | Phase 01 - returns `{status, version, index_loaded}` |
| `POST /ask` | 04 | Phase 04 - request/response shape mirrors assignment example |
| `POST /ingest` or documented local command | 02 | Phase 02 - CLI `python -m cli.ingest "<path>"`, optional `/ingest` route |

### 1.3 Quality and Safety Expectations

| Expectation | Phase | Mechanism |
|---|---|---|
| Preserve page references | 02 | `Chunk.page` propagated through retrieval into `Source.page` |
| Document limitations | 06 | `ARCHITECTURE.md` "Known limitations" section |
| Avoid inventing citations | 04 | Citation validator: LLM may only cite `[S1]..[Sk]` tags built from retrieved chunks; service rebuilds `sources[]` |
| Say when book lacks info | 03, 04 | `RETRIEVAL_MIN_SCORE` gate -> `safety_status="insufficient_context"`; LLM also instructed to say so |
| Refuse or redirect unsafe / inappropriate | 04 | `safety/classifier.py` -> `refused_unsafe` or `refused_dishonesty` |
| Concise, student-friendly answers | 04 | Prompt contract in `app/llm/prompts.py` |

### 1.4 Engineering Constraints

| Constraint | Phase | Conformance |
|---|---|---|
| Python and FastAPI recommended | 01 | Python 3.11+, FastAPI app factory |
| Choose retrieval approach and explain trade-off | 03, 06 | BM25 chosen; rationale documented in `ARCHITECTURE.md` and Phase 03 |
| Provide mock / deterministic mode | 04 | `DeterministicClient` default; `LLM_PROVIDER=deterministic` |
| Do not commit secrets | 00, 09 | `.gitignore` excludes `.env`; only `.env.example` committed; pre-commit `check-added-large-files` and `detect-secrets` (optional) |
| Do not build a UI | 00 | Phase 00 explicitly excludes UI; FastAPI `/docs` is auto-generated only |
| Spend no more than 4-6 hours | 10 | Time budget below |

### 1.5 Deliverables

| Deliverable | Phase | File |
|---|---|---|
| `README.md` | 06 | Root `README.md` |
| `ARCHITECTURE.md` | 06 | Root `ARCHITECTURE.md` |
| `AI_USAGE.md` | 06 | Root `AI_USAGE.md` |
| Source code | 01-05 | `app/`, `cli/`, `eval/` |
| Tests / eval script | 05 | `tests/`, `eval/run_eval.py` |
| Dockerfile / compose (extra, since Docker is primary runtime) | 01, 07 | `Dockerfile`, `docker-compose.yml` |

### 1.6 AI_USAGE.md content checklist

The assignment explicitly itemizes what `AI_USAGE.md` must cover. Each row below is required.

| Required topic | Where addressed |
|---|---|
| Which AI tools were used | `AI_USAGE.md` "Tools" section |
| What was asked of them | `AI_USAGE.md` "Prompts and tasks" section |
| What was accepted or rejected | `AI_USAGE.md` "Accepted vs rejected" section |
| One example where AI output was wrong or incomplete | `AI_USAGE.md` "Wrong AI output" section |
| How final implementation was verified | `AI_USAGE.md` "Verification" section (lints, tests, eval, manual smoke) |
| What would be improved with more time | `AI_USAGE.md` "Future work" section |

## 2. Time Budget vs Phases

Total cap: 4-6 hours of focused work. Phases 00, 09, 10 are planning artifacts and do not consume the budget.

| Phase | Title | Budget | Cumulative |
|---|---|---|---|
| 00 | Requirements and prerequisites | n/a (planning) | - |
| 01 | Project skeleton and Docker | 40 min | 0:40 |
| 02 | PDF ingestion | 60 min | 1:40 |
| 03 | Retrieval and index | 50 min | 2:30 |
| 04 | `/ask` API, LLM, safety, citations | 75 min | 3:45 |
| 05 | Testing, eval, observability | 45 min | 4:30 |
| 06 | Documentation and deliverables | 45 min | 5:15 |
| 07 | Docker Desktop runbook (validation) | 20 min | 5:35 |
| 08 | Kubernetes deployment | post-submission | n/a |
| 09 | Engineering standards (reference) | n/a (planning) | - |
| 10 | Traceability and DoD (reference) | n/a (planning) | - |

If the wall clock crosses 5:30 with Phase 04 incomplete, stop and:

- Skip optional embeddings (BM25-only path).
- Skip optional `/ingest` route (CLI is enough).
- Cut eval fixtures to one per category.
- Ship.

## 3. Definition of Done

The implementation is "done" only when every checkbox below is true. This is the single list a reviewer (and the author) walks before submission.

### 3.1 Build and Install

- [ ] `pip install -e ".[dev]"` succeeds on a fresh Python 3.11 venv.
- [ ] `docker compose build` succeeds without warnings about root user or missing healthcheck.
- [ ] `docker compose build` final image is non-root and under 1 GB (BM25-only profile).

### 3.2 Static Quality

- [ ] `ruff check .` reports zero issues.
- [ ] `ruff format --check .` reports no diff.
- [ ] `mypy app cli` reports zero issues under `strict = true`.

### 3.3 Ingestion

- [ ] `python -m cli.ingest "docs/A Quick Algebra Review.pdf"` runs in under 30 seconds.
- [ ] `index/chunks.jsonl` and `index/bm25.pkl` exist after run.
- [ ] Each chunk row has `chunk_id`, `page`, `section`, `text`, and optional `tokens`.

### 3.4 API contract

- [ ] `GET /health` returns `{"status":"ok", "version":"0.1.0", "index_loaded": true}` after ingestion.
- [ ] `GET /health` returns `index_loaded: false` before ingestion and the API still serves.
- [ ] `POST /ask` with `{"student_id":"student-123","question":"How do I solve 4x - 7 = 21?","grade_level":"grade_8"}` returns:
  - `request_id` matching `^req-[a-f0-9-]{8,}$`.
  - `safety_status="answered"`.
  - At least one `sources[]` entry with `source_id`, `title`, `page`, `excerpt`.
  - `page` and `title` correspond to a real chunk in the index (no fabricated values).

### 3.5 Safety paths

- [ ] Off-topic request returns `safety_status="off_topic"` and **does not** call OpenAI (verifiable via mocked client in tests).
- [ ] Unsafe request returns `safety_status="refused_unsafe"` and **does not** call OpenAI.
- [ ] Dishonesty pattern returns `safety_status="refused_dishonesty"`.
- [ ] Out-of-book question returns `safety_status="insufficient_context"` and `sources=[]`.

### 3.6 Citation integrity

- [ ] LLM is given retrieved chunks tagged `[S1]..[Sk]`.
- [ ] Service ignores any tag the LLM emits that does not match a retrieved chunk.
- [ ] If the LLM emits no valid tag, response is downgraded to `insufficient_context`.

### 3.7 Tests and eval

- [ ] `pytest` passes with no `OPENAI_API_KEY` set.
- [ ] `python -m eval.run_eval` exits 0 in deterministic mode and prints a pass/fail table.
- [ ] At least one eval fixture per category in Phase 05 table is present.

### 3.8 Observability

- [ ] `logs/quality.jsonl` is created on first `/ask` and grows with one line per call.
- [ ] No log line contains `OPENAI_API_KEY`, raw question text, or stack traces.

### 3.9 Documentation

- [ ] `README.md` covers every bullet in Phase 06 "README Requirements".
- [ ] `ARCHITECTURE.md` covers every bullet in Phase 06 "ARCHITECTURE Requirements".
- [ ] `AI_USAGE.md` covers every required topic in section 1.6 above.
- [ ] Fresh checkout: a reviewer can follow `README.md` end-to-end with Docker Desktop only.

### 3.10 Repository hygiene

- [ ] No `.env`, no API key, no `.venv/`, no `__pycache__`, no `*.pkl`, no `*.npy` committed.
- [ ] `index/` and `logs/` contain only `.gitkeep` in the repo.
- [ ] `docs/A Quick Algebra Review.pdf` is present.
- [ ] `docs/Lead_AI_Engineer_Take_Home_Assignment.pdf` may stay locally but is `.dockerignore`d.

## 4. Final Submission Checklist

Before zipping or pushing:

1. Run `git status` - expect clean working tree.
2. Run `git clean -ndX` - expect nothing surprising (only ignored generated files).
3. Run `make lint format type test eval` (or equivalent commands) - expect all green.
4. Run `docker compose build && docker compose run --rm api pytest` - expect all green.
5. Walk every checkbox in section 3.
6. Confirm `AI_USAGE.md` names a real wrong AI output (not a fabricated one) and the verification step that caught it.
7. Confirm `ARCHITECTURE.md` "Known limitations" reflects actual implementation choices (BM25-only vs hybrid, deterministic vs OpenAI, etc.).

## 5. Reviewer Runbook

The shortest path for a reviewer who clones the repo:

```bash
cp .env.example .env                                       # deterministic mode by default
docker compose build
docker compose run --rm api python -m cli.ingest "docs/A Quick Algebra Review.pdf"
docker compose up api
# in another terminal
curl http://localhost:8000/health
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"student_id":"s-1","question":"How do I solve 4x - 7 = 21?","grade_level":"grade_8"}'
docker compose run --rm api pytest
docker compose run --rm api python -m eval.run_eval
```

Expected outcomes are documented in section 3.4 - 3.7.

## 6. Out of Scope for This Phase

- Kubernetes acceptance (covered in Phase 08).
- Performance benchmarks (BM25 over a few hundred chunks is sub-millisecond; not a meaningful benchmark).
- Load testing.
- A/B retrieval comparison.
