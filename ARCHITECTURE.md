# Architecture

## Goal

Answer student questions about an algebra textbook (`A Quick Algebra Review.pdf`) with an
LLM grounded in real page-level citations, refusing unsafe and dishonesty requests, and saying
"the textbook doesn't cover this" when retrieval fails.

## High-Level Flow

```mermaid
flowchart TB
    subgraph Ingestion["One-time ingestion (CLI or POST /ingest)"]
        PDF[A Quick Algebra Review.pdf<br/>31 pages] --> P[parser<br/>pypdf]
        P --> S[sectioner<br/>TOC + alias table]
        S --> C[chunker<br/>~2200 chars + 350 overlap]
        C --> CJ[(chunks.jsonl)]
        C --> BP[(bm25.pkl)]
    end
    subgraph Query["Per-request query path (POST /ask)"]
        Q[Question] --> SC[Safety classifier]
        SC -->|in_scope| R[BM25 retriever]
        SC -->|refused / off_topic| RR[Canned refusal]
        R --> TG{Threshold gate<br/>score + coverage}
        TG -->|fail| IC[insufficient_context]
        TG -->|pass| L[LLM<br/>deterministic OR azure_openai]
        L --> CV[Citation validator<br/>drop unknown tags]
        CV -->|no valid tag| IC
        CV -->|valid tags| RESP[AskResponse + sources]
    end
    CJ --> R
    BP --> R
    RR --> QL[(logs/quality.jsonl)]
    IC --> QL
    RESP --> QL
```

A visual version is also available at
[architecture/system-architecture.drawio](architecture/system-architecture.drawio)
(open with [draw.io](https://app.diagrams.net/) or the VS Code extension).

## Design Choices and Trade-offs

### Retrieval: BM25 (with embeddings as an optional later seam)

The assignment lists TF-IDF, BM25, embeddings, hybrid, and vector DBs as acceptable. I chose
**BM25** as the primary retriever because:

- Algebra questions frequently contain exact terms and symbols (`PEMDAS`, `solve`, `4x`,
  `equation`). BM25 rewards exact term matches.
- BM25 = TF-IDF + term-frequency saturation + length normalization. Same dependency footprint,
  strictly better ranking on heterogeneous chunk lengths.
- No model download. No GPU. No API quota. Deterministic and fast.
- Trade-off: BM25 misses paraphrase. The `Retriever` Protocol and `EMBEDDING_PROVIDER` knob
  make it cheap to add a sentence-transformers embedder + Reciprocal Rank Fusion later.

Why not a vector DB? 31 pages, ~31 chunks. A vector DB is operational overhead for a corpus
that fits in RAM 1000x over.

### PDF Ingestion: pypdf

The assignment notes the PDF is mostly digital text with extraction challenges. `pypdf` is the
lowest-friction extractor in the Python ecosystem and handles digital PDFs well. We
normalize whitespace but preserve newlines so the sectioner can detect heading lines.

Two real extraction issues turned up:

1. **TOC abbreviations.** The TOC lists `Rationals` and `Radicals`; the actual section headings
   read `Rational Expressions` and `Radical Expressions`. The sectioner uses an alias table
   (canonical title → ordered list of headings to search for).
2. **Layout noise.** Example boxes extract with stacked numerators/denominators as separate
   tokens (e.g. `21 yy / 21 xx`). We keep them in the chunks for recall but use the first
   sentence (capped at 240 chars) as the excerpt so reviewers don't see those fragments in
   the source listing.

### Chunking

Character-windowed, ~2200 chars with 350-char overlap, hard split at page boundaries. Reasons:

- Token-aware chunking would require a tokenizer dependency for a small win.
- Chunks that do not cross pages → every chunk trivially has a correct page number.
- Overlap protects retrieval recall when an answer straddles a chunk boundary.

### LLM: Azure OpenAI Responses API + Deterministic Mock

The default `LLM_PROVIDER=deterministic` returns a stable, structured answer composed from the
top retrieved chunk, with a `[S1]` citation. This is the default for tests so they never need
a network or a key.

`LLM_PROVIDER=azure_openai` calls `https://<resource>.openai.azure.com/openai/responses` with
the model deployment from `AZURE_OPENAI_MODEL` (e.g. `gpt-5.2-codex`). The client uses raw
`urllib` to avoid pinning the openai SDK. Failure modes:

- `HTTPError` → log status + raise `LLMProviderError`.
- `URLError` (DNS, TCP, TLS) → log + raise.
- Empty response → log + raise.
- The /ask service catches `LLMProviderError` and returns `safety_status="insufficient_context"`
  with the canned message. The client never sees a 500.

### Citation Integrity

The model is given retrieved chunks tagged `[S1]..[Sk]`. The service:

1. Extracts the tags the model emitted from the answer text.
2. Drops any tag the model invented (not in the retrieved set).
3. Builds the public `sources[]` from validated tags only, reading `page`, `section`, and
   excerpt from the actual chunk metadata (not from the model output).
4. If no valid citation remains, downgrades the response to `insufficient_context`.

This is the single most important guarantee: the model cannot fabricate a page number or a
section heading.

### Safety: Rule-based Classifier (Pre-LLM)

`app/safety/classifier.py` is a deterministic regex-based classifier that runs **before**
retrieval. It returns one of `in_scope`, `off_topic`, `unsafe`, `dishonesty`. The /ask service
short-circuits non-in-scope intents with a canned refusal message and **does not call the LLM**.

Rationale:

- Spending LLM budget on inputs we can identify lexically is wasteful and racy.
- Deterministic refusals are auditable.
- Trade-off: keyword-based classifiers miss adversarial paraphrases. A production deployment
  would add a model-graded second layer.

### Insufficient Context Gate

After retrieval, two independent signals must both pass or the service returns
`insufficient_context` and never calls the LLM:

1. **Top BM25 score** (`top_score >= RETRIEVAL_MIN_SCORE`, default `4.0`, raw BM25 units).
   Filters queries that no chunk matches even weakly.
2. **Query coverage** (`coverage >= RETRIEVAL_MIN_COVERAGE`, default `0.5`).
   `coverage = |query content tokens ∩ corpus vocabulary| / |query content tokens|`. A query
   like *"How do I solve a partial differential equation using Fourier series?"* has a high
   raw BM25 score (because `solve`, `equation` match), but only 0.33 coverage because
   `partial`, `differential`, `fourier`, `series` are not in the algebra corpus vocabulary.
   The coverage check catches this; the score check alone would not.

This double gate prevents the LLM from hallucinating answers for off-book questions that
slip past the safety classifier.

### Observability

`app/obs/logger.py` writes one JSON line per `/ask` to `logs/quality.jsonl`. The quality log:

- Records `safety_status`, `top_score`, retrieval/LLM/total latency, source count, llm_mode.
- Records `question_hash` (sha1 of normalized question), **never** the raw question.
- Records `request_id`, the same UUID-derived id the response carries.
- Never logs API keys or stack traces.

### Configuration

One `Settings` class in `app/config.py` using `pydantic-settings`. No module reads `os.environ`
directly. `extra="ignore"` so the build doesn't fail when extra env vars are present (compose
sometimes injects platform-specific ones).

## Repository Layout

```
app/
  api/         routes, schemas, error envelope, request-id middleware
  ingest/      parser, sectioner, chunker, pipeline
  retrieval/   chunk store, BM25, hybrid, embedder Protocol
  llm/         base Protocol, deterministic client, Azure OpenAI client, prompts
  safety/      classifier + refusal text
  services/    ask_service (orchestration), citation_validator
  obs/         quality logger
cli/           python -m cli.ingest
eval/          run_eval + fixtures.jsonl
tests/
  unit/        pure-function tests
  integration/ FastAPI TestClient tests
```

Code conventions: ruff (lint + format), mypy strict on `app` and `cli`, pytest with
`unit` / `integration` split. Configuration lives in [pyproject.toml](pyproject.toml).

## Failure Modes and Responses

| Failure | Detection | Response |
|---|---|---|
| Empty / whitespace question | Pydantic validator | 422 `validation_error` |
| Bad `student_id` format | Pydantic validator | 422 `validation_error` |
| Question > `MAX_QUESTION_CHARS` | Pydantic validator | 422 `validation_error` |
| `/ask` before ingestion | Route checks `chunks_path` | 503 `index_not_ready` |
| Unsafe / dishonesty / off-topic input | Safety classifier | 200 with refusal `safety_status` |
| Retrieval below threshold | Service gate | 200 `insufficient_context` |
| LLM emits no valid citation | Citation validator | 200 `insufficient_context` |
| LLM provider HTTP error | `LLMProviderError` | 200 `insufficient_context` (graceful) |
| Unhandled exception | Global handler | 500 `internal_error`, no stack trace in body |

The choice to map upstream LLM failures to `insufficient_context` (vs 503) is deliberate: the
student gets a useful message and the API stays "up" from their perspective. The failure is
visible in `logs/quality.jsonl` for the operator.

## Scaling Notes

- **Single PDF.** Today the index loads once at first `/ask` and is cached. For a multi-PDF
  catalog, swap `BM25Retriever` for a per-document index registry keyed by book id.
- **Hybrid retrieval.** `HybridRetriever` is a thin shim; wiring in sentence-transformers and
  RRF is a small change.
- **External vector store.** Behind the `Retriever` Protocol. Likely Qdrant or pgvector if we
  outgrow in-memory.
- **Async ingestion.** Today `/ingest` is synchronous. For large corpora, move to a job queue
  (Celery, RQ, or a Kubernetes Job).
- **Horizontal scaling.** The API is stateless except for the in-memory index. Mount the same
  PVC for `index/` across replicas, or shard by document and route at the ingress.

## Runtime

- **Docker Desktop first.** Multi-stage build, non-root user, healthcheck on `/health`, bind
  mounts for `docs/` (read-only), `index/`, `logs/`.
- **Kubernetes later.** Optional GitOps deployment is included under [k8s/](k8s/) +
  [argocd/](argocd/) + [azure-pipelines.yml](azure-pipelines.yml). Deployment + Service +
  ConfigMap + Secret (`AZURE_OPENAI_API_KEY` only), PVCs for index/logs. See
  [docs/k3s-deployment.md](docs/k3s-deployment.md) for the full runbook.

## Tests and Evaluation

- 31 tests across unit and integration. All pass without an API key (deterministic mode).
- Eval script (`eval/run_eval.py`) walks 7 fixture categories: in-scope exact, paraphrase,
  concept, off-topic, unsafe, dishonesty, insufficient-context. Exits non-zero on failure.
