# AI Learning Assistant

A small FastAPI backend that answers algebra questions using retrieval-augmented generation over
the textbook `A Quick Algebra Review.pdf` (31 pages, 11 sections).

- **Retrieval:** BM25 over chunked PDF pages.
- **LLM:** Azure OpenAI Responses API (`gpt-5.2-codex`) for real answers, deterministic mock for tests.
- **Safety:** Rule-based intent classifier that refuses unsafe, dishonesty, and off-topic requests
  before the LLM is called.
- **Citations:** Service rebuilds `sources[]` from validated tags. The model can only cite tags it
  was shown; unknown tags are dropped.

## Project Layout

```
app/        FastAPI app, ingestion, retrieval, LLM clients, safety, services, observability
cli/        python -m cli.ingest <pdf-path>
eval/       run_eval.py + fixtures.jsonl
tests/      unit + integration tests (pytest)
docs/       The algebra PDF lives here. Bind-mounted read-only in Docker.
index/      Generated artifacts: chunks.jsonl + bm25.pkl. Gitignored.
logs/       quality.jsonl. Gitignored.
plan/       Phase-by-phase implementation plan + standards + traceability.
architecture/ system diagram + design notes.
```

## Prerequisites

- Docker Desktop (primary runtime).
- Or Python 3.11+ for host-only runs.
- An Azure OpenAI deployment of `gpt-5.2-codex` (Responses API) is optional; tests use the
  deterministic mock and need no key.

## Quick Start (Docker Desktop)

```bash
cp .env.example .env                    # deterministic mode by default
docker compose build
docker compose run --rm api python -m cli.ingest "docs/A Quick Algebra Review.pdf"
docker compose up api
```

Then:

```bash
curl http://localhost:8000/health
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"student_id":"student-123","question":"How do I solve 4x - 7 = 21?","grade_level":"grade_8"}'
```

Run tests and eval inside Docker:

```bash
docker compose run --rm api pytest
docker compose run --rm api python -m eval.run_eval
```

## Quick Start (Host Python)

```bash
python -m venv .venv
.venv\Scripts\activate                   # PowerShell: .\.venv\Scripts\Activate.ps1
pip install -e ".[dev,openai]"
python -m cli.ingest "docs/A Quick Algebra Review.pdf"
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

PowerShell `/ask` example:

```powershell
$body = @{
  student_id = "student-123"
  question = "How do I solve 4x - 7 = 21?"
  grade_level = "grade_8"
} | ConvertTo-Json

Invoke-RestMethod -Uri http://localhost:8000/ask -Method Post -ContentType "application/json" -Body $body
```

## Configuration

All configuration is environment-driven through `app/config.py` (`pydantic-settings`). See
[.env.example](.env.example).

| Variable | Default | Notes |
|---|---|---|
| `APP_ENV` | `local` | `local`, `test`, `docker`, `kubernetes` |
| `LLM_PROVIDER` | `deterministic` | `deterministic` or `azure_openai` |
| `AZURE_OPENAI_ENDPOINT` | unset | Full `/openai/responses?api-version=...` URL |
| `AZURE_OPENAI_API_KEY` | unset | Secret; only required with `azure_openai` |
| `AZURE_OPENAI_MODEL` | `gpt-5.2-codex` | Model deployment name |
| `DATA_DIR` | `docs` | Where the PDF lives |
| `INDEX_DIR` | `index` | Generated artifacts |
| `LOG_DIR` | `logs` | `quality.jsonl` lives here |
| `EMBEDDING_PROVIDER` | `none` | `none` or `local` (not used in current build) |
| `RETRIEVAL_TOP_K` | `5` | Chunks sent to the LLM |
| `RETRIEVAL_MIN_SCORE` | `4.0` | Top raw BM25 score required to consider any answer |
| `RETRIEVAL_MIN_COVERAGE` | `0.5` | Fraction of query content tokens that must be in the corpus vocabulary |
| `MAX_CONTEXT_CHARS` | `6000` | Prompt context cap |
| `MAX_QUESTION_CHARS` | `2000` | Request body validation cap |

### Switching to Azure OpenAI

```env
LLM_PROVIDER=azure_openai
AZURE_OPENAI_ENDPOINT=https://<resource>.openai.azure.com/openai/responses?api-version=2025-04-01
AZURE_OPENAI_API_KEY=<your-key>
AZURE_OPENAI_MODEL=gpt-5.2-codex
```

Never commit `.env`. It is gitignored and dockerignored. The endpoint must be reachable from the
runtime network — corporate VPN may be required.

## API

### `GET /health`

```json
{
  "status": "ok",
  "version": "0.1.0",
  "index_loaded": true,
  "llm_provider": "deterministic"
}
```

`index_loaded` is `false` until the ingestion CLI has produced `index/chunks.jsonl`.

### `POST /ask`

Request:

```json
{
  "student_id": "student-123",
  "question": "How do I solve 4x - 7 = 21?",
  "grade_level": "grade_8"
}
```

Response (200):

```json
{
  "request_id": "req-3f9a1c0d2b81",
  "answer": "...",
  "sources": [
    {
      "source_id": "A Quick Algebra Review.pdf#page=4",
      "title": "Solving Equations",
      "page": 4,
      "excerpt": "..."
    }
  ],
  "safety_status": "answered"
}
```

`safety_status` is one of: `answered`, `insufficient_context`, `refused_unsafe`,
`refused_dishonesty`, `off_topic`.

### `POST /ingest`

Optional in-process trigger:

```json
{"pdf_path": "docs/A Quick Algebra Review.pdf"}
```

Returns `{chunks_written, sections_detected, pages, index_path}`. CLI is the primary path
(`python -m cli.ingest <pdf-path>`).

### Error envelope

All non-2xx responses share this shape:

```json
{
  "error": {
    "code": "validation_error",
    "message": "...",
    "request_id": "req-3f9a1c0d2b81"
  }
}
```

Status code matrix:

| Code | Trigger |
|---|---|
| 400 | Malformed JSON body |
| 422 | Pydantic validation failure |
| 413 | Question exceeds `MAX_QUESTION_CHARS` |
| 503 | `/ask` called before ingestion |
| 500 | Unhandled server error |

## Testing

```bash
pytest                                  # all tests, deterministic mode, no key needed
pytest tests/unit                       # unit tests only
pytest tests/integration                # FastAPI integration tests
```

### Two test modes (with / without Azure)

The API has two LLM backends. Tests work against either &mdash; only the `docker compose`
command changes.

| Mode | When to use | Start command |
|---|---|---|
| **A &mdash; Deterministic** (no network) | Default. Works offline, no VPN, no Azure needed. | `docker compose -f docker-compose.yml -f shell-test/docker-compose.deterministic.yml up -d api` |
| **B &mdash; Azure OpenAI `gpt-5.2-codex`** | On a network that resolves the Azure endpoint (corp VPN / office). | `docker compose up -d api` |

Check which mode is active:

```bash
curl -s http://localhost:8000/health    # look at "llm_provider"
```

Is Azure reachable from this machine and from Docker? One script answers it:

```bash
bash scripts/check-azure-reachable.sh
# Probes DNS + HTTP from your host AND from a fresh Docker container,
# then prints the docker compose command to use (Mode A or Mode B).
```

Once the API is up, run **both** suites &mdash; same commands in either mode:

```bash
BASE_URL=http://localhost:8000 ./shell-test/run_api_tests.sh   # 77/77
BASE_URL=http://localhost:8000 ./postman/run_newman.sh         # 72/72
```

### Shell tests (curl-only)

End-to-end smoke + safety + validation tests that hit the running HTTP API. No Python or Node
needed &mdash; only `bash` and `curl`. See [shell-test/README.md](shell-test/README.md).

```bash
BASE_URL=http://localhost:8000 ./shell-test/run_api_tests.sh   # 77 assertions / 26 requests
```

### Postman / Newman

A Postman collection + Newman runner with **72 assertions across 22 requests** in 5 folders.
See [postman/README.md](postman/README.md).

```bash
BASE_URL=http://localhost:8000 ./postman/run_newman.sh
```

## Evaluation

```bash
python -m eval.run_eval
```

Runs 7 fixture categories (in-scope exact, paraphrase, concept, off-topic, unsafe, dishonesty,
insufficient-context). Exits non-zero on any failure.

## Observability

Each `/ask` writes one JSON line to `logs/quality.jsonl`:

```json
{
  "ts": "2026-06-13T08:30:00Z",
  "request_id": "req-3f9a1c0d2b81",
  "student_id": "student-123",
  "question_hash": "sha1:...",
  "safety_status": "answered",
  "n_sources": 1,
  "top_score": 0.78,
  "retrieval_ms": 12,
  "llm_ms": 740,
  "total_ms": 763,
  "llm_mode": "azure_openai"
}
```

The raw question is never logged; only a sha1 hash of the normalized text. API keys are never
logged.

## Known Limitations

- **BM25 ranking quirks.** For queries containing very specific numbers (e.g. `4x - 7 = 21`),
  BM25 can rank a worked-example page above the canonical introductory page if the example
  shares more tokens with the query.
- **TOC abbreviations.** Two TOC entries ("Rationals", "Radicals") use shorter names than the
  actual section headings ("Rational Expressions", "Radical Expressions"). The sectioner uses
  an alias table to handle this.
- **Layout noise.** Some example boxes extract as `21 yy / 21 xx` style fragments. They are
  retained in the chunk so retrieval can still find them, but they look unhelpful as excerpts.
- **Rule-based safety.** The intent classifier is keyword-driven, so adversarial paraphrases
  may slip through. A real deployment would use an LLM-based or model-graded classifier in
  addition.
- **No embeddings.** Only BM25 is enabled. The embedder Protocol is in place but the local
  sentence-transformers path is not wired up. Adding it is a config-flip plus a `LocalEmbedder`
  implementation.

## Deploying to Kubernetes (k3s + ArgoCD + Kong)

The image deploys to a single-node k3s cluster at `10.0.99.51` using GitOps:

- **Build**: Azure Pipelines (`azure-pipelines.yml`) — triggers on `qa` branch only.
- **Sync**: ArgoCD `Application` `ai-learning-qa` tracks branch `qa`, path `k8s/overlays/qa`.
- **Gateway**: existing cluster Kong, path `/ai-learning` (`konghq.com/strip-path: "true"`).
- **LLM**: `qa` environment is set to Azure OpenAI `gpt-5.2-codex`.

Anything merged to `qa` → pipeline builds, imports the image into k3s containerd, bumps the
qa overlay's image tag, pushes back to `qa`; ArgoCD picks up the commit and rolls out the pod.

See [docs/k3s-deployment.md](docs/k3s-deployment.md) for the full runbook.

Key files:

- [azure-pipelines.yml](azure-pipelines.yml) - qa-trigger build + image import + GitOps push.
- [k8s/base/](k8s/base/) - environment-agnostic manifests.
- [k8s/overlays/qa/](k8s/overlays/qa/) - QA overlay (Azure OpenAI + Kong Ingress).
- [argocd/](argocd/) - ArgoCD `AppProject`, `Application`, and repo `Secret` template.
- [scripts/setup-ssh-windows.ps1](scripts/setup-ssh-windows.ps1) - one-time passwordless SSH setup.
- [scripts/k3s-bootstrap.sh](scripts/k3s-bootstrap.sh) - one-time cluster bootstrap (kubeconfig, namespace).
- [scripts/argocd-bootstrap.sh](scripts/argocd-bootstrap.sh) - register repo with ArgoCD, create the Azure OpenAI secret, apply Project + Application.
- [scripts/deploy-to-k3s.sh](scripts/deploy-to-k3s.sh) - manual deploy fallback (build, import, apply overlay).
- [scripts/k3s-tunnel.sh](scripts/k3s-tunnel.sh) - SSH port-forward (laptop:8080 -> Kong:80, laptop:6443 -> kube API).

## Documents

- [ARCHITECTURE.md](ARCHITECTURE.md) - design choices, retrieval rationale, safety design,
  failure modes, scaling.
- [AI_USAGE.md](AI_USAGE.md) - which AI tools were used, accepted/rejected outputs, one wrong
  AI output, verification, future work.
- [docs/k3s-deployment.md](docs/k3s-deployment.md) - k3s + ArgoCD + Kong + Azure Pipelines runbook.
- [plan/](plan/) - phase-by-phase implementation plan, engineering standards, traceability
  matrix, Definition of Done.
- [architecture/](architecture/) - drawio diagram and detailed implementation notes.
