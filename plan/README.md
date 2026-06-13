# Implementation Plan Index

This folder is the review plan before implementation starts. It is based on the assignment in [../docs/Lead_AI_Engineer_Take_Home_Assignment.pdf](../docs/Lead_AI_Engineer_Take_Home_Assignment.pdf) and the architecture notes in [../architecture/implementation-plan.md](../architecture/implementation-plan.md).

The runtime strategy is:

1. Build and validate everything inside Docker Desktop first.
2. Keep local Python execution available for fast tests, but do not depend on the host machine for the final demo.
3. Deploy to Kubernetes only after the Docker image, environment variables, health endpoint, ingestion, API flow, logs, and tests are stable.

## Phase Files

| Phase | File | Purpose | Time budget |
|---|---|---|---|
| 00 | [00-requirements-prerequisites.md](00-requirements-prerequisites.md) | Assignment requirements, prerequisites, API keys, embedding choices, and key decisions | planning |
| 01 | [01-project-skeleton-and-docker.md](01-project-skeleton-and-docker.md) | Source layout, FastAPI skeleton, Dockerfile, Compose setup, and health endpoint | 40 min |
| 02 | [02-pdf-ingestion.md](02-pdf-ingestion.md) | PDF parsing, section detection, chunking, and index creation | 60 min |
| 03 | [03-retrieval-and-index.md](03-retrieval-and-index.md) | BM25-first retrieval, optional embeddings, ranking, thresholds, and source metadata | 50 min |
| 04 | [04-ask-api-llm-and-safety.md](04-ask-api-llm-and-safety.md) | `/ask` flow, OpenAI client, deterministic client, prompt contract, safety, and citations | 75 min |
| 05 | [05-testing-evaluation-and-observability.md](05-testing-evaluation-and-observability.md) | Unit tests, integration tests, eval script, structured logs, and quality signals | 45 min |
| 06 | [06-documentation-and-deliverables.md](06-documentation-and-deliverables.md) | README, ARCHITECTURE, AI_USAGE, final submission checklist | 45 min |
| 07 | [07-docker-desktop-runbook.md](07-docker-desktop-runbook.md) | Exact Docker Desktop commands and acceptance checks for local container execution | 20 min |
| 08 | [08-kubernetes-deployment-plan.md](08-kubernetes-deployment-plan.md) | Kubernetes manifests, secrets, config, volumes, probes, and deployment validation | post-submission |
| 09 | [09-engineering-standards-and-folder-structure.md](09-engineering-standards-and-folder-structure.md) | Canonical folder tree, ruff/mypy config, Pydantic/FastAPI/logging conventions, Docker security, Git hygiene | reference |
| 10 | [10-requirements-traceability-and-definition-of-done.md](10-requirements-traceability-and-definition-of-done.md) | Per-requirement traceability matrix, time budget, end-to-end Definition of Done | reference |

Phases 00, 09, 10 are planning and reference artifacts and do not consume the 4-6 hour implementation budget. Implementation phases (01-07) sum to roughly 5h 35m, leaving headroom for debugging.

## Phase Dependencies

```text
00 (decisions)
  └─► 09 (standards) ─┐
                      ├─► 01 (skeleton + docker)
                      │     └─► 02 (ingestion)
                      │           └─► 03 (retrieval)
                      │                 └─► 04 (ask + llm + safety)
                      │                       └─► 05 (tests + eval + logs)
                      │                             └─► 06 (docs)
                      │                                   └─► 07 (docker validation) ──► 08 (k8s, later)
                      └─► 10 (traceability + DoD applied at every gate)
```

Phase 09 is referenced by every implementation phase. Phase 10 is the single checklist a reviewer (or the author) walks before shipping.

## Review Rule

Implementation should not start until these files are reviewed and the open choices in [00-requirements-prerequisites.md](00-requirements-prerequisites.md) are confirmed. Phases 09 and 10 are the contract; if anything in 01-08 contradicts them, fix the implementation phase, not the standards.

## Recommended Choices

- Backend: Python 3.11 + FastAPI.
- Runtime: Docker Desktop first, Kubernetes later.
- LLM: OpenAI `gpt-4o-mini` for real answers, deterministic mock for tests.
- Retrieval: BM25-first, with optional local embeddings if install time and model download are acceptable.
- Index storage: local files inside a mounted Docker volume or bind mount.
- Lint/format/type: ruff (lint+format) and mypy strict.
- Tests: pytest with `tests/unit/` and `tests/integration/` split.

## Quick Reference: Requirements to Phases

Full matrix lives in [Phase 10](10-requirements-traceability-and-definition-of-done.md). One-line summary:

- Ingest PDF → Phase 02.
- Retrieve context → Phase 03.
- LLM answer → Phase 04.
- Page + section citations → Phase 02 + 04.
- Unsafe / dishonesty / off-topic handling → Phase 04.
- Quality logs → Phase 05.
- Tests and eval → Phase 05.
- `GET /health` → Phase 01. `POST /ask` → Phase 04. `POST /ingest` or CLI → Phase 02.
- README / ARCHITECTURE / AI_USAGE → Phase 06.
- Deterministic mock mode → Phase 04.
- No secrets, no UI → Phase 00 + 09.
