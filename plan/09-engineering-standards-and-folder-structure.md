# Phase 09 - Engineering Standards and Folder Structure

## Goal

Define the single source of truth for repo layout, Python toolchain, code style, typing, FastAPI patterns, error envelope, logging, testing, Docker security, and Git hygiene. Every other phase must conform to this file.

## 1. Canonical Folder Structure

This is the only authoritative tree. All other phase files must match it.

```text
.
├── .dockerignore
├── .editorconfig
├── .env.example
├── .gitignore
├── .pre-commit-config.yaml
├── ARCHITECTURE.md
├── AI_USAGE.md
├── Dockerfile
├── Makefile
├── README.md
├── docker-compose.yml
├── pyproject.toml
├── docs/
│   └── A Quick Algebra Review.pdf
├── app/
│   ├── __init__.py
│   ├── main.py                    # FastAPI app factory + lifespan
│   ├── config.py                  # pydantic-settings Settings
│   ├── api/
│   │   ├── __init__.py
│   │   ├── schemas.py             # AskRequest, AskResponse, Source, HealthResponse, ErrorResponse
│   │   ├── errors.py              # exception handlers + error envelope
│   │   ├── routes_health.py
│   │   ├── routes_ask.py
│   │   └── routes_ingest.py
│   ├── ingest/
│   │   ├── __init__.py
│   │   ├── models.py              # PageText, Section, Chunk
│   │   ├── parser.py              # pypdf -> PageText[]
│   │   ├── sectioner.py           # PageText[] -> Section[]
│   │   ├── chunker.py             # Section[] -> Chunk[]
│   │   └── pipeline.py            # orchestrates parser -> sectioner -> chunker -> writer
│   ├── retrieval/
│   │   ├── __init__.py
│   │   ├── models.py              # RetrievalResult
│   │   ├── store.py               # load/save chunks.jsonl + bm25.pkl + embeddings.npy
│   │   ├── bm25.py                # BM25Retriever
│   │   ├── embedder.py            # Embedder Protocol + LocalSTEmbedder + NoOpEmbedder
│   │   └── hybrid.py              # HybridRetriever with RRF
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── base.py                # LLMClient Protocol + AnswerRequest/AnswerResult dataclasses
│   │   ├── deterministic.py       # DeterministicClient
│   │   ├── openai_client.py       # OpenAIClient
│   │   └── prompts.py             # system prompt template + tag builders
│   ├── safety/
│   │   ├── __init__.py
│   │   ├── classifier.py          # rule-based intent classifier
│   │   └── refusals.py            # canned refusal/redirect strings
│   ├── services/
│   │   ├── __init__.py
│   │   ├── ask_service.py         # orchestrates safety -> retrieval -> gate -> llm -> validator -> log
│   │   └── citation_validator.py  # enforces [S1] tag policy and source rebuild
│   └── obs/
│       ├── __init__.py
│       └── logger.py              # JSONL writer for logs/quality.jsonl
├── cli/
│   ├── __init__.py
│   └── ingest.py                  # python -m cli.ingest <pdf-path>
├── eval/
│   ├── __init__.py
│   ├── fixtures.jsonl
│   └── run_eval.py
├── tests/
│   ├── __init__.py
│   ├── conftest.py                # shared fixtures: settings_override, test_client, tiny_index
│   ├── fixtures/
│   │   └── README.md              # describes test fixtures
│   ├── unit/
│   │   ├── __init__.py
│   │   ├── test_parser.py
│   │   ├── test_sectioner.py
│   │   ├── test_chunker.py
│   │   ├── test_retriever.py
│   │   ├── test_safety.py
│   │   └── test_citation_validator.py
│   └── integration/
│       ├── __init__.py
│       ├── test_health.py
│       └── test_ask_endpoint.py
├── index/                          # generated artifacts, gitignored
│   └── .gitkeep
├── logs/                           # generated logs, gitignored
│   └── .gitkeep
└── k8s/                            # phase 08 deliverables
    ├── namespace.yaml
    ├── configmap.yaml
    ├── secret.example.yaml
    ├── deployment.yaml
    ├── service.yaml
    ├── ingress.yaml
    ├── pvc-index.yaml
    ├── pvc-logs.yaml
    └── job-ingest.yaml
```

Rules:

- Every Python package directory has `__init__.py`. Empty file is fine.
- Generated directories (`index/`, `logs/`) contain only `.gitkeep` in the repo.
- `app/` is a flat package, not a `src/` layout. Reason: simpler imports for a small assignment.
- Shared Pydantic value objects live in `<subpackage>/models.py`. API request/response models live in `app/api/schemas.py`. We do not introduce a global `domain/` package.

## 2. Python and Packaging

- Python 3.11 minimum. Pin in `pyproject.toml` `[project] requires-python = ">=3.11,<3.13"`.
- Build system: `pyproject.toml` only. No `setup.py`, no `requirements.txt`.
- Dependency manager: pip with `pyproject.toml`. Optional: generate a `requirements.lock` via `pip-compile` for reproducible Docker builds.
- Runtime dependencies kept minimal:
  - `fastapi`
  - `uvicorn[standard]`
  - `pydantic`
  - `pydantic-settings`
  - `pypdf`
  - `rank-bm25`
  - `numpy` (only if embeddings enabled)
  - `sentence-transformers` (optional extra)
  - `openai` (optional extra)
- Dev dependencies under `[project.optional-dependencies]` group `dev`:
  - `pytest`
  - `pytest-asyncio`
  - `httpx`
  - `ruff`
  - `mypy`
  - `pre-commit`

Sample `pyproject.toml` skeleton:

```toml
[project]
name = "ai-learning-assistant"
version = "0.1.0"
requires-python = ">=3.11,<3.13"
dependencies = [
  "fastapi>=0.115",
  "uvicorn[standard]>=0.30",
  "pydantic>=2.7",
  "pydantic-settings>=2.4",
  "pypdf>=4.2",
  "rank-bm25>=0.2.2",
]

[project.optional-dependencies]
embeddings = ["numpy>=1.26", "sentence-transformers>=3.0"]
openai = ["openai>=1.40"]
dev = [
  "pytest>=8",
  "pytest-asyncio>=0.23",
  "httpx>=0.27",
  "ruff>=0.6",
  "mypy>=1.10",
  "pre-commit>=3.7",
]

[tool.ruff]
line-length = 100
target-version = "py311"
src = ["app", "cli", "eval", "tests"]

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "SIM", "ASYNC", "RUF"]
ignore = ["E501"]

[tool.ruff.lint.isort]
known-first-party = ["app", "cli", "eval"]

[tool.mypy]
python_version = "3.11"
strict = true
files = ["app", "cli"]

[tool.pytest.ini_options]
addopts = "-ra -q"
testpaths = ["tests"]
asyncio_mode = "auto"
markers = ["integration: end-to-end tests that exercise the API"]
```

## 3. Code Style: Ruff

- Ruff handles both linting and formatting. No black, no isort, no flake8.
- Line length 100. Long string literals and URLs may exceed.
- Import order managed by `ruff format` + isort rules above.
- Run locally:

```bash
ruff check .
ruff format .
```

- CI gate (if added): `ruff check . --output-format=github`.

## 4. Type Checking: mypy

- `strict = true` on `app/` and `cli/`.
- `tests/` runs with default strictness (relaxed) because fixtures and monkeypatching get noisy under strict mode.
- All public functions and methods carry type annotations.
- Prefer `from __future__ import annotations` at the top of each module so forward refs work cleanly.
- Use `typing.Protocol` for swappable seams (`LLMClient`, `Embedder`, `Retriever`).
- Avoid `Any`. If unavoidable (e.g. third-party untyped), confine it to one cast at the boundary.

## 5. Pydantic Conventions

- Pydantic v2.
- API request/response models: `app/api/schemas.py`. Field-level docstrings via `Field(..., description=...)` so OpenAPI is self-explanatory.
- Internal value objects (e.g. `Chunk`, `RetrievalResult`): use `model_config = ConfigDict(frozen=True)` so they hash and cannot mutate by accident.
- Use explicit field names, not aliases. The assignment's response shape uses snake_case, which matches Python conventions; no alias generator needed.
- Use `model_dump(mode="json")` when serializing to disk so types like `datetime` are JSON-safe.

## 6. FastAPI Conventions

- Single app factory in `app/main.py`:

```python
def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="AI Learning Assistant", version="0.1.0")
    app.include_router(health_router)
    app.include_router(ask_router)
    app.include_router(ingest_router)
    register_exception_handlers(app)
    return app

app = create_app()
```

- Every route declares `response_model=...`.
- All route handlers are `async def`. CPU-bound work (BM25 scoring, embedding) is wrapped with `fastapi.concurrency.run_in_threadpool` to avoid blocking the event loop.
- Services and clients are injected via FastAPI `Depends(...)` so tests can override.
- CORS is **not** enabled. There is no UI. If a reviewer hits the API from a browser to `/docs`, same-origin works.
- OpenAPI docs at `/docs` and `/redoc` are left enabled (FastAPI default). They are part of the deliverable so a reviewer can explore the contract without reading code.
- No API version prefix. Routes are `/health`, `/ask`, `/ingest` to match the assignment example exactly.

## 7. Error Handling and Response Envelope

- One error envelope across all 4xx/5xx:

```json
{
  "error": {
    "code": "validation_error",
    "message": "question must not be empty",
    "request_id": "req-..."
  }
}
```

- Pydantic model `ErrorResponse` in `app/api/schemas.py`. Custom handlers in `app/api/errors.py` translate `RequestValidationError`, `HTTPException`, and unhandled exceptions into this shape.
- HTTP status code matrix:

| Status | When |
|---|---|
| 200 | Successful `/health`, `/ask`, `/ingest` |
| 400 | Malformed JSON body |
| 422 | Pydantic validation failure (FastAPI default body shape replaced with our envelope) |
| 413 | Request body too large (`question` > 2000 chars) |
| 500 | Unhandled server error (logged with `request_id`, never leaks stack trace to client) |
| 503 | `index_loaded=false` when `/ask` is called before ingestion |

- Never return raw stack traces. Never include API key or env values in error messages.

## 8. Logging

- Use stdlib `logging` configured once at app startup. No `structlog` dependency to keep the image small.
- A single JSON-formatted handler writes to stdout (captured by Docker) plus a JSONL file under `logs/`.
- One log line per request:
  - Standard fields: `ts`, `level`, `event`, `request_id`, `route`, `status_code`, `latency_ms`.
- Quality log (`logs/quality.jsonl`) is written by `app/obs/logger.py` and shaped per Phase 05.
- **Never log**: raw API keys, raw `OPENAI_API_KEY`, raw `.env` values, full PDF text, full question content. Log `question_hash` (sha1 of normalized text) instead of the question.
- Log levels:
  - `INFO`: request lifecycle, ingestion progress.
  - `WARNING`: insufficient context, safety refusal.
  - `ERROR`: LLM provider failure, citation validation failure.

## 9. Configuration

- All env config flows through one `Settings` class in `app/config.py` using `pydantic_settings.BaseSettings`.
- `get_settings()` is `@lru_cache()` and used as a FastAPI dependency.
- No module reads `os.environ` directly. If you find yourself doing that, route it through `Settings`.
- Required env vars are listed in Phase 00, with defaults safe for deterministic mode.
- `Settings` rejects unknown env vars (`extra="forbid"`) so typos fail fast.

## 10. Async vs Sync

- Route handlers: `async def`.
- Blocking I/O inside handlers: wrap with `run_in_threadpool`.
- CPU-heavy work (BM25 scoring of thousands of chunks, embedding): same wrap. For an algebra textbook with a few hundred chunks this is not strictly necessary, but the pattern is in place if the corpus grows.
- Background ingestion via `/ingest` is acceptable as a synchronous endpoint that returns after completion. There is no job queue. If you want non-blocking ingestion, document it as a limitation rather than adding Celery/RQ.

## 11. Testing

- `pytest` is the only test runner.
- Layout:
  - `tests/unit/` - pure functions, no FastAPI app, no disk writes outside tmp_path.
  - `tests/integration/` - boots the FastAPI app via `TestClient`, may load a tiny index built on the fly.
- `tests/conftest.py` provides shared fixtures:
  - `settings_override` - returns a `Settings` configured with `tmp_path` for index/logs.
  - `test_client` - `TestClient` with overridden dependencies (deterministic LLM, tmp settings).
  - `tiny_index` - builds a 3-chunk BM25 index from inline strings.
- Markers:
  - `@pytest.mark.integration` on integration tests so they can be run separately.
- Coverage target: 80% on `app/`. Not strictly enforced in CI but used as a guideline. Skip coverage on `app/llm/openai_client.py` (network) and `app/main.py` (wiring).
- Naming: `test_<module>.py` mirrors source module. Test function names describe the scenario: `test_chunker_keeps_section_metadata`, not `test_1`.
- Tests must not require an `OPENAI_API_KEY`. All tests run in deterministic mode.

## 12. Pre-commit

- Optional but recommended `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.6.9
    hooks:
      - id: ruff
        args: [--fix]
      - id: ruff-format
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.6.0
    hooks:
      - id: end-of-file-fixer
      - id: trailing-whitespace
      - id: check-yaml
      - id: check-added-large-files
        args: [--maxkb=2048]
```

- Install: `pre-commit install`.
- If a reviewer skips pre-commit, ruff still runs in CI / Docker test command.

## 13. Git Hygiene

- `.gitignore` essentials:

```gitignore
.venv/
__pycache__/
*.pyc
*.pkl
*.npy
.env
.env.*
!.env.example
index/*
!index/.gitkeep
logs/*
!logs/.gitkeep
.pytest_cache/
.mypy_cache/
.ruff_cache/
.coverage
htmlcov/
.DS_Store
*.egg-info/
dist/
build/
```

- `.dockerignore` mirrors `.gitignore` plus:

```dockerignore
.git/
.github/
tests/
eval/
docs/Lead_AI_Engineer_Take_Home_Assignment.pdf
plan/
architecture/
README.md
ARCHITECTURE.md
AI_USAGE.md
```

(The PDF the app actually serves stays in the image; the assignment PDF and planning docs do not need to ship.)

- Commit message convention: short imperative subject (`feat: add bm25 retriever`, `fix: handle empty page text`, `docs: clarify ingestion contract`). Optional body explains the why. Conventional Commits not strictly required.
- One logical change per commit. Do not bundle ingestion and retrieval in one commit.

## 14. Dockerfile Security

Patterns required in `Dockerfile`:

- Multi-stage build:
  - `builder` stage installs dependencies into a virtualenv.
  - `runtime` stage copies the venv and app code only.
- Base image: `python:3.11-slim`. No `latest` tag.
- Non-root user:

```dockerfile
RUN useradd --create-home --shell /usr/sbin/nologin appuser
USER appuser
```

- No pip cache in the final image (`PIP_NO_CACHE_DIR=1`).
- `HEALTHCHECK` pointing at `/health`:

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request,sys; \
      sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health').status == 200 else 1)"
```

- Read-only bind mount for `docs/`:

```yaml
# docker-compose.yml
volumes:
  - ./docs:/app/docs:ro
  - ./index:/app/index
  - ./logs:/app/logs
```

- `docker-compose.yml` services run with `restart: unless-stopped` and `init: true` so signals propagate.
- No secrets baked into the image. `OPENAI_API_KEY` only via env file.

## 15. Makefile Convenience

A `Makefile` at the repo root collects the most-used commands so a reviewer can `make help` and see them. Optional but recommended.

```makefile
.PHONY: help install lint format type test eval ingest run docker-build docker-up docker-test

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-15s %s\n", $$1, $$2}'

install: ## install dev deps into active venv
	pip install -e ".[dev,embeddings,openai]"

lint: ## ruff lint
	ruff check .

format: ## ruff format
	ruff format .

type: ## mypy strict
	mypy app cli

test: ## run all tests in deterministic mode
	pytest

eval: ## run eval fixtures
	python -m eval.run_eval

ingest: ## build the index locally
	python -m cli.ingest "docs/A Quick Algebra Review.pdf"

run: ## run the API locally
	uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

docker-build: ## build docker image
	docker compose build

docker-up: ## run api in docker
	docker compose up api

docker-test: ## run tests in docker
	docker compose run --rm api pytest
```

## 16. Acceptance Checks

- A reviewer can run `ruff check .` and `mypy app cli` with no errors.
- `pytest` passes in deterministic mode without an API key.
- `pip install -e ".[dev]"` succeeds on a fresh Python 3.11 venv.
- `docker compose build` produces a non-root image under 1 GB without optional extras.
- Every module under `app/` matches a path in the canonical tree above.
- No module reads `os.environ` directly; every env var goes through `Settings`.
- No raw question text, no API keys, no stack traces appear in `logs/quality.jsonl` or stdout.
- All Pydantic models that flow over the wire have descriptions on their fields.

## Out of Scope for This Phase

- CI/CD pipeline definitions (a `.github/workflows/ci.yml` is acceptable to include but not required).
- Code formatters other than ruff.
- Sphinx or mkdocs site.
- Property-based testing (hypothesis).
