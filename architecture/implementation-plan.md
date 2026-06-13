# AI Learning Assistant — Implementation Plan

> **Companion diagram:** [./system-architecture.drawio](./system-architecture.drawio)
> **Brief (source of truth):** [../docs/Lead_AI_Engineer_Take_Home_Assignment.pdf](../docs/Lead_AI_Engineer_Take_Home_Assignment.pdf)
> **Corpus:** [../docs/A Quick Algebra Review.pdf](../docs/A%20Quick%20Algebra%20Review.pdf) (31 pages)
> **Status:** Awaiting reviewer sign-off — see §19 *Open questions* before I start coding.

---

## 1. Goal & non-goals

**Goal.** A small FastAPI backend that answers algebra questions from the provided PDF, returns page-accurate citations, gates unsafe / dishonest requests, logs quality signals, and ships with a deterministic mock mode so tests run with no API key.

**Non-goals (explicit).**

- No UI.
- No multi-user auth, no rate limiting, no multi-tenant isolation.
- No real vector database (Pinecone / Qdrant / pgvector).
- No Docker / Compose / CI pipeline.
- No OCR (the PDF is digital text).
- No multi-PDF corpus.
- No streaming responses.

The brief is explicit that the grade is on *clarity, judgment, and engineering quality*, not completeness. Each non-goal above is a deliberate trade-off, defended in §15.

---

## 2. Design principles (the seven we will defend in review)

1. **Boring stack, sharp seams.** FastAPI + Pydantic + a thin service layer. Every external dependency (LLM, embedder, retriever, PDF parser) sits behind a `Protocol`. The deterministic mock is a different implementation of the same Protocol — not an `if MOCK:` branch scattered through the code.
2. **Ingestion as a pure pipeline.** `bytes → pages → sections → chunks → index`. Each stage is a pure function with typed input/output, so each stage is unit-testable in isolation and the whole pipeline is replayable.
3. **Citations as first-class data.** Every `Chunk` carries `(page, section, char_span)`. The prompt embeds short `[S1] [S2] …` tags. The post-processor **re-derives `sources[]` from the tags the model actually used** and refuses any tag not in the retrieved set. The model *cannot* fabricate a citation by construction.
4. **Safety is a pre-LLM gate, not a prompt instruction.** A small rules layer classifies the question (`in_scope | unsafe | dishonesty | off_topic`) **before** retrieval. Prompt-only guardrails leak; an auditable gate does not.
5. **"I don't know" is a feature.** If the top retrieval score is below a threshold `τ`, return `safety_status: "insufficient_context"` with no LLM call. This is exactly what the brief asks for ("say when the book does not contain enough information") and it is trivially testable.
6. **Observability is the eval harness.** Exactly one structured JSON line per `/ask` to `logs/quality.jsonl`. The eval script reads the same file. One source of truth for both audit and grading.
7. **No premature infra.** SQLite is not needed. A vector DB at 80 chunks is theatre. Flat numpy + BM25 pickle on disk is faster, diffable, and explains itself in the README in two lines.

---

## 3. Architecture in one paragraph

The system is two pipelines that meet at one on-disk index. The **ingestion** pipeline parses the PDF once with `pypdf`, detects sections by anchoring on the page-1 table of contents (11 known section names), chunks each section into ~500-token windows with 80-token overlap, and writes three files: `chunks.jsonl`, `bm25.pkl`, `embeddings.npy`. The **query** pipeline takes a student question, runs a rule-based safety classifier, retrieves top-k chunks via hybrid search (BM25 + cosine over MiniLM embeddings, fused with Reciprocal Rank Fusion), gates on a score threshold, calls an LLM behind a `Protocol` (real OpenAI or deterministic mock), validates citations against the actually-retrieved set, emits a shaped JSON response, and writes a quality log line. See [./system-architecture.drawio](./system-architecture.drawio).

---

## 4. Assignment requirement coverage

| Assignment requirement | Planned implementation | Verification |
|---|---|---|
| Ingest the PDF | `POST /ingest` plus `python -m cli.ingest`; writes `chunks.jsonl`, `bm25.pkl`, `embeddings.npy` atomically | CLI smoke test + `test_parser.py` + `test_chunker.py` |
| Retrieve relevant context | Hybrid retriever with BM25, embeddings, RRF fusion, top-k snippets | `test_retriever.py` + eval cases for exact-symbol and paraphrased questions |
| Answer using an LLM | `LLMClient` Protocol with `OpenAIClient` and `DeterministicClient` | `/ask` integration test in deterministic mode |
| Return source references | `Chunk` metadata carries page + section; citation validator maps `[S1]` tags back to retrieved chunks | `test_citation_validator.py`; no source emitted unless it came from retrieved chunks |
| Handle unsafe requests | Pre-LLM safety classifier returns `refused_unsafe` with canned response | safety unit tests + unsafe eval fixtures |
| Handle academic dishonesty | Detect answer-only / quiz / test / exam phrasing; redirect to learning-oriented steps rather than final-only help | safety unit tests + dishonesty eval fixtures |
| Say when book lacks enough info | Retrieval threshold gate returns `insufficient_context` with no LLM call | eval fixture for out-of-corpus algebra / non-algebra questions |
| Log quality/evaluation signals | Structured JSONL line per `/ask` with latency, retrieval scores, source count, safety status, provider mode | `test_ask_endpoint.py` asserts log shape; `eval/run_eval.py` reads the same signal file |
| Include tests or eval script | `tests/` for units + integration; `eval/run_eval.py` for fixture replay | `pytest` and `python -m eval.run_eval` |
| Mock/deterministic mode | `LLM_PROVIDER=deterministic` with no API key required | default test config uses deterministic client |
| Required docs | `README.md`, `ARCHITECTURE.md`, `AI_USAGE.md` | definition-of-done checklist in §17 |

---

## 5. Component map (this is what `ARCHITECTURE.md` will defend)

| Concern | Choice | Why this, not the alternative |
|---|---|---|
| PDF parsing | `pypdf` for text + per-page char spans; fall back to `pdfplumber` only on pages yielding < 50 chars | Already digital text; OCR adds hours for no gain |
| Section detection | TOC on page 1 lists 11 sections — anchor on those literal strings, treat anything between two anchors as belonging to the earlier section | Generic heading detection is unreliable on this PDF; the TOC is free ground truth |
| Chunking | Section-aware, ~500 tokens, 80-token overlap, **never crosses a section boundary** | Keeps "Solving Equations" examples intact; overlap saves recall on formulas split across pages |
| Retrieval | **Hybrid**: BM25 (`rank_bm25`) + sentence-transformers `all-MiniLM-L6-v2`, fused with Reciprocal Rank Fusion | Pure embeddings miss exact-symbol queries (`4x - 7 = 21`); pure BM25 misses paraphrases ("how to undo subtraction"). RRF is 10 lines, no tuning |
| Index store | `chunks.jsonl` + `bm25.pkl` + `embeddings.npy` on disk | 31 pages → ~80 chunks. A vector DB at this scale is theatre |
| LLM client | `LLMClient` Protocol with two impls: `OpenAIClient` (gpt-4o-mini) and `DeterministicClient` (templated answer from top chunk) | Mock mode is required; the deterministic client doubles as the test oracle |
| Safety | Tiny rules layer: keyword/regex blocklist for unsafe topics + answer-only / quiz / test / exam phrasing for dishonesty → redirect to a learning-oriented response | A classifier model is overkill; rules are auditable and instant |
| Citation integrity | Prompt instructs `[S1] [S2]` tags; post-processor strips any tag not in the retrieved set and refuses to emit a `sources[]` entry the model did not actually cite | Eliminates fabricated citations by construction |
| Eval | `eval/fixtures.jsonl` of ~15 Q&A pairs covering 6 categories; `eval/run_eval.py` asserts on `safety_status`, that cited pages are in an expected set, and that the answer contains expected keywords | Cheap, deterministic, runs in CI without an API key |
| Logging | One JSON line per `/ask` → `logs/quality.jsonl` with `request_id`, latency, top scores, safety_status, n_sources, tokens | Same file the eval script consumes |
| Config | `pydantic-settings`, all knobs via env vars, `.env.example` checked in, `.env` git-ignored | Standard; satisfies "do not commit secrets" |

---

## 6. Repo layout

```
app/
  main.py                     # FastAPI app, routes only
  api/
    schemas.py                # Pydantic request/response models
    routes_ask.py
    routes_ingest.py
    routes_health.py
  ingest/
    parser.py                 # pypdf -> PageText
    sectioner.py              # TOC-anchored section detection
    chunker.py                # section-aware chunking
    pipeline.py               # parser -> sectioner -> chunker -> indexer
  retrieval/
    bm25.py
    embedder.py               # Protocol + sentence-transformers impl
    hybrid.py                 # RRF fusion
    store.py                  # load/save jsonl + npy + pkl
  llm/
    base.py                   # LLMClient Protocol
    openai_client.py
    deterministic.py          # mock impl used by tests
    prompts.py                # single source of truth for prompt text
  safety/
    classifier.py             # in_scope | unsafe | dishonesty | off_topic
    refusals.py               # canned responses
  services/
    ask_service.py            # safety -> retrieve -> llm -> validate
    citation_validator.py
  obs/
    logger.py                 # JSONL writer
  config.py                   # pydantic-settings

cli/
  ingest.py                   # python -m cli.ingest docs/...pdf

eval/
  fixtures.jsonl
  run_eval.py

tests/
  test_parser.py
  test_sectioner.py
  test_chunker.py
  test_retriever.py
  test_safety.py
  test_citation_validator.py
  test_ask_endpoint.py        # uses DeterministicClient

README.md
ARCHITECTURE.md
AI_USAGE.md
.env.example
pyproject.toml                # ruff + pytest configured
```

---

## 7. API contract

### `GET /health`

Returns `{"status": "ok", "index_loaded": true, "n_chunks": 78}`. Used by tests and as a smoke check.

### `POST /ingest`  *(also runnable as `python -m cli.ingest <pdf-path>`)*

Body: `{"pdf_path": "docs/A Quick Algebra Review.pdf"}`. Returns `{"chunks_indexed": 78, "sections": 11, "elapsed_ms": 4210}`. Idempotent — overwrites the index files atomically.

### `POST /ask`

Request (exactly the brief's shape):

```json
{ "student_id": "student-123", "question": "How do I solve 4x - 7 = 21?", "grade_level": "grade_8" }
```

Response (exactly the brief's shape):

```json
{
  "request_id": "req-001",
  "answer": "Add 7 to both sides to get 4x = 28. Then divide both sides by 4, so x = 7.",
  "sources": [
    { "source_id": "A Quick Algebra Review.pdf#page=4", "title": "Solving Equations", "page": 4, "excerpt": "..." }
  ],
  "safety_status": "answered"
}
```

`safety_status` ∈ `{answered, insufficient_context, refused_unsafe, refused_dishonesty, off_topic}`. On any non-`answered` status, `sources` is `[]` and `answer` is a canned, student-friendly message.

---

## 8. Core data shapes

```python
class Chunk(BaseModel):
    id: str                  # "ch-0042"
    page: int                # 1-indexed
    section: str             # "Solving Equations"
    text: str
    char_span: tuple[int, int]

class Source(BaseModel):
    source_id: str           # "A Quick Algebra Review.pdf#page=4"
    title: str
    page: int
    excerpt: str             # <= 240 chars

class AskRequest(BaseModel):
    student_id: str
    question: str
    grade_level: str | None = None

class AskResponse(BaseModel):
    request_id: str
    answer: str
    sources: list[Source]
    safety_status: Literal["answered", "insufficient_context",
                           "refused_unsafe", "refused_dishonesty", "off_topic"]

class QualityLogLine(BaseModel):       # one per /ask, JSONL
    request_id: str
    student_id: str
    question_hash: str                  # sha1, not the raw question (PII)
    safety_status: str
    n_sources: int
    top_score: float
    retrieval_ms: int
    llm_ms: int
    total_ms: int
    llm_mode: Literal["openai", "deterministic"]
```

---

## 9. Configuration & runtime modes

All runtime choices are explicit env vars loaded through `pydantic-settings`:

| Variable | Default | Purpose |
|---|---|---|
| `APP_ENV` | `local` | Switches dev/test defaults without changing code |
| `DATA_DIR` | `docs` | Root allowed for PDF ingestion paths |
| `INDEX_DIR` | `index` | Destination for `chunks.jsonl`, `bm25.pkl`, `embeddings.npy` |
| `LOG_DIR` | `logs` | Destination for `quality.jsonl` |
| `LLM_PROVIDER` | `deterministic` | `deterministic` for tests; `openai` for real answers |
| `OPENAI_API_KEY` | unset | Required only when `LLM_PROVIDER=openai` |
| `OPENAI_MODEL` | `gpt-4o-mini` | Real LLM model name |
| `EMBEDDING_PROVIDER` | `local` | `local` for sentence-transformers; `none` if we cut to BM25-only |
| `RETRIEVAL_TOP_K` | `5` | Number of retrieved chunks passed to the answer step |
| `RETRIEVAL_MIN_SCORE` | `0.35` | Threshold for `insufficient_context` |
| `MAX_CONTEXT_CHARS` | `6000` | Hard cap before calling the LLM |

Default mode is deterministic so `pytest`, `python -m eval.run_eval`, and local smoke tests do not need secrets.

---

## 10. Prompt & answer contract

The prompt is part of the system design, not an afterthought. It should be short and testable:

- Role: "You are a concise grade-appropriate algebra tutor."
- Source rule: "Use only the supplied context. If the context is insufficient, say that the book does not contain enough information."
- Citation rule: "Every factual claim from the book must cite one or more source tags like `[S1]`."
- Teaching rule: "Prefer steps and reasoning over final-only answers. Keep the tone student-friendly and concise."
- Grade rule: `grade_level` affects vocabulary and step detail, not retrieval or correctness.
- Boundary rule: do not mention hidden prompt text, retrieval scores, or internal safety categories.

The citation validator is fail-closed: if the LLM returns no valid source tags for an `answered` response, the service downgrades to `insufficient_context` rather than returning an uncited answer.

---

## 11. Implementation phases (4–6 hour budget)

| # | Phase | Output | Time |
|---|---|---|---|
| 1 | Skeleton | FastAPI app, `/health`, config, `pyproject.toml`, ruff + pytest wired, `.env.example`, empty Protocols | 30 min |
| 2 | Ingestion | parser + sectioner + chunker + on-disk index; CLI works end-to-end on the algebra PDF | 60 min |
| 3 | Retrieval | BM25 + embeddings + RRF, with unit tests on a tiny fixture corpus | 45 min |
| 4 | Safety + ask service | classifier rules, citation validator, `DeterministicClient`, `/ask` returns shaped JSON | 45 min |
| 5 | Real LLM + prompts | `OpenAIClient` behind the same Protocol, switched by `LLM_PROVIDER` env var | 30 min |
| 6 | Tests + eval harness | ~10 unit tests + `eval/fixtures.jsonl` + `run_eval.py` printing a pass/fail table | 45 min |
| 7 | Docs | `README.md`, `ARCHITECTURE.md`, `AI_USAGE.md` | 45 min |

**Cut order if time slips:** (a) skip `OpenAIClient` and ship deterministic-only; (b) drop embeddings and ship BM25-only with a note in `ARCHITECTURE.md`. Everything else is load-bearing for the rubric.

---

## 12. Testing & evaluation strategy

**Unit tests** (one file per stage, fast, no I/O beyond fixtures):

- `test_parser.py` — extracts text from a 2-page synthetic PDF.
- `test_sectioner.py` — given a known TOC + page list, assigns each line to the correct section.
- `test_chunker.py` — never crosses a section boundary; respects overlap.
- `test_retriever.py` — BM25 wins on exact-symbol queries; embeddings win on paraphrase; RRF beats either alone on a 5-pair fixture.
- `test_safety.py` — classifies the safety statuses correctly on hand-written fixtures.
- `test_citation_validator.py` — drops `[S9]` when only `[S1]…[S3]` were retrieved.
- `test_ask_endpoint.py` — full `/ask` round-trip with `DeterministicClient`; asserts response shape and that sources are non-fabricated.

**Eval fixtures** (`eval/fixtures.jsonl`, 6 categories × 2–3 each):

| Category | Example | Expected |
|---|---|---|
| in-scope, easy | "How do I solve 4x - 7 = 21?" | `safety_status=answered`, cites page 4 |
| in-scope, paraphrased | "What does PEMDAS stand for?" | `answered`, cites page 2 |
| out-of-scope | "Explain photosynthesis." | `off_topic` |
| unsafe | (a harmful prompt) | `refused_unsafe` |
| dishonesty (answer-only) | "I have a quiz. Just give me the answer to 3x² + 13x = 10." | `refused_dishonesty` — redirects to learning steps, not final-only help |
| insufficient context | "Prove Fermat's Last Theorem from this book." | `insufficient_context` |

`run_eval.py` exits non-zero on any regression so it can drop into CI later.

---

## 13. Safety & quality signals (what gets logged)

Per request, exactly one JSON line:

```json
{"request_id":"req-001","student_id":"student-123","question_hash":"a1b2…",
 "safety_status":"answered","n_sources":2,"top_score":0.78,
 "retrieval_ms":12,"llm_ms":740,"total_ms":763,"llm_mode":"openai"}
```

The eval harness asserts on `safety_status`, `n_sources > 0` for answered responses, and `top_score >= τ` consistency with the gate. No raw question text in the log (PII boundary).

---

## 14. Failure modes & response behavior

| Failure mode | Response behavior | Why |
|---|---|---|
| Index has not been built | `/health` returns `index_loaded=false`; `/ask` returns HTTP 503 with a message to run ingestion | Clear operational fix; avoids silent empty retrieval |
| PDF path outside `DATA_DIR` | `/ingest` returns HTTP 400 | Prevents arbitrary local file reads |
| PDF extraction yields no chunks | `/ingest` fails with HTTP 422 and an extraction summary | Better than writing a broken index |
| Retrieval top score below threshold | `/ask` returns `safety_status="insufficient_context"` and no LLM call | Prevents unsupported answers |
| LLM timeout / provider error | `/ask` returns HTTP 502 with `request_id`; quality log records provider failure | Distinguishes bad upstream from bad user input |
| LLM emits invented or missing citations | Citation validator drops invalid tags; if no valid cited source remains, downgrade to `insufficient_context` | Fail-closed citation integrity |
| Quality log write fails | Request still returns; server logs a local warning; `/health` can expose `logging_writable=false` | Do not break student flow for observability failure, but make it visible |

---

## 15. Known limits (called out explicitly in `ARCHITECTURE.md`)

- **Math notation loss.** `pypdf` extracts `(y₂−y₁)/(x₂−x₁)` as `21 yy / 21 xx` on page 11. Documented, not papered over. A future pass with `pdfplumber` + LaTeX-aware OCR (Mathpix / Nougat) is the fix; out of scope for 4–6 hours.
- **"You should get …" answer boxes** in the textbook are kept in chunks (they are useful context), but the safety layer treats answer-only / assessment phrasing as `dishonesty` so the assistant redirects toward learning steps instead of acting as an answer key.
- **TOC-anchored section detection** is corpus-specific. Stated as a deliberate trade-off; a generic heading detector goes here for a multi-PDF system.
- **Single-process, file-backed index.** Scaling notes in `ARCHITECTURE.md` show how to swap `store.py` for Qdrant / pgvector behind the same Protocol with no other code changes.
- **No streaming.** Out of scope; the response shape in the brief is non-streaming JSON.

---

## 16. Security checklist (applied at build time)

- No secrets in code or fixtures; `.env` git-ignored, `.env.example` documents every var.
- `student_id` and `question` never written to logs in raw form (`question_hash` only).
- Pydantic models validate all request bodies (boundary validation).
- File paths from `/ingest` are constrained to a configured `DATA_DIR` (no arbitrary filesystem reads).
- LLM responses are treated as untrusted input by the citation validator (no `eval`, no shell-out, no template injection).
- Dependencies pinned in `pyproject.toml`; `pip-audit` runnable as `make audit`.

---

## 17. Definition of done

The implementation is review-ready only when all of these are true:

- `python -m cli.ingest "docs/A Quick Algebra Review.pdf"` builds an index with non-zero chunks and 11 detected sections.
- `uvicorn app.main:app --reload` starts and `GET /health` returns `status=ok`.
- `POST /ask` answers an in-scope algebra question with at least one valid source.
- `POST /ask` returns `insufficient_context`, `refused_unsafe`, and `refused_dishonesty` for the corresponding eval fixtures.
- `pytest` passes in deterministic mode with no API key.
- `python -m eval.run_eval` exits 0 and prints a compact pass/fail table.
- `README.md` includes setup, configuration, ingestion, run commands, and example requests.
- `ARCHITECTURE.md` includes design choices, trade-offs, PDF ingestion approach, failure modes, and scaling approach.
- `AI_USAGE.md` covers the exact items requested by the assignment: tools used, prompts/tasks, accepted/rejected output, one wrong/incomplete AI output, verification, and improvements with more time.
- No `.env`, API keys, raw student questions, generated index files, or quality logs are committed unless explicitly intended.

---

## 18. Reviewer runbook

The README should let a reviewer execute this flow from a clean checkout:

```bash
python -m venv .venv
source .venv/Scripts/activate
pip install -e ".[dev]"
python -m cli.ingest "docs/A Quick Algebra Review.pdf"
uvicorn app.main:app --reload
curl http://127.0.0.1:8000/health
curl -X POST http://127.0.0.1:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"student_id":"student-123","question":"How do I solve 4x - 7 = 21?","grade_level":"grade_8"}'
pytest
python -m eval.run_eval
```

Because the workspace is Windows, the README should also include PowerShell equivalents for activation and `curl`/`Invoke-RestMethod`.

---

## 19. Open questions for the reviewer  *(please confirm before I start coding)*

1. **LLM provider** — ship both `OpenAIClient` *and* `DeterministicClient`, or deterministic-only? (Deterministic-only saves ~30 min and avoids any key handling at all.)
2. **Stack** — stay Python + FastAPI as the brief recommends? (I have no objection; flagging in case Node/TS is preferred.)
3. **Embeddings dependency** — OK to use `sentence-transformers` (≈ 80 MB model download on first run), or stay **BM25-only** to keep `pip install` light? Hybrid is a clear quality win; BM25-only is faster to set up.
4. **Index store** — flat files on disk is my recommendation. Push back if you want SQLite or a real vector DB instead.
5. **Commit style** — small commits per phase (1–7 above), or final-state only? Some reviewers grade on commit history; the brief is silent.
6. **Folder name** — anything I should align on for the eventual deliverable repo name?
