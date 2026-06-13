# Phase 06 - Documentation and Deliverables

## Goal

Create final reviewer-facing documentation and ensure the submission package matches the assignment exactly.

## Files to Create

- `README.md`
- `ARCHITECTURE.md`
- `AI_USAGE.md`
- `.env.example`
- Optional: `Makefile` or command section in README

Do not create extra documentation that distracts from the assignment unless it directly helps the reviewer run or understand the solution.

## README Requirements

Must include:

- Project overview.
- Prerequisites.
- Docker Desktop setup.
- `.env` configuration.
- Ingestion command.
- API run command.
- `GET /health` example.
- `POST /ask` example.
- How to run tests.
- How to run eval.
- How to use OpenAI mode.
- How deterministic mode works.
- Known limitations.

## ARCHITECTURE Requirements

Must include:

- Design choices.
- Trade-offs.
- PDF ingestion approach.
- Retrieval approach.
- LLM and prompt approach.
- Citation integrity approach.
- Safety handling.
- Failure modes.
- Scaling approach.
- Docker runtime notes.
- Kubernetes deployment path.

## AI_USAGE Requirements

The assignment explicitly asks this file to cover:

- Which AI tools were used.
- What was asked of them.
- What was accepted or rejected.
- One example where AI output was wrong or incomplete.
- How final implementation was verified.
- What would be improved with more time.

This file should be honest and specific. It should not claim AI produced correct code without human review.

## Final Submission Contents

Required:

- Source code.
- `README.md`.
- `ARCHITECTURE.md`.
- `AI_USAGE.md`.
- Tests or eval script.
- `Dockerfile` and `docker-compose.yml` because Docker Desktop is our first runtime target.
- `.env.example`.

Should not include:

- `.env`.
- API keys.
- `.venv`.
- Large generated model cache.
- Raw logs, unless intentionally included as examples.
- Generated index files, unless we decide reviewer convenience is worth it.

## Acceptance Checks

- Fresh checkout can be run using README only.
- README command sequence works in Docker Desktop.
- Docs match actual implemented behavior.
- No secrets are present in docs or code.
- Deliverables satisfy every bullet in the assignment PDF.
