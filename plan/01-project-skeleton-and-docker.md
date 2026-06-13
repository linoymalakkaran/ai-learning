# Phase 01 - Project Skeleton and Docker Baseline

## Goal

Create the minimal runnable backend skeleton and container setup before implementing RAG behavior.

This phase proves:

- The project has a clean source layout.
- FastAPI starts successfully.
- Docker Desktop can build and run the service.
- `/health` works from outside the container.

## Files to Create

Application:

- `app/main.py`
- `app/config.py`
- `app/api/schemas.py`
- `app/api/routes_health.py`
- `app/api/routes_ask.py` placeholder
- `app/api/routes_ingest.py` placeholder

Project tooling:

- `pyproject.toml`
- `.env.example`
- `.gitignore`
- `README.md` initial setup section

Docker:

- `Dockerfile`
- `docker-compose.yml`
- `.dockerignore`

Tests:

- `tests/test_health.py`

## Docker Design

Container command:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Compose service:

- Service name: `api`
- Host port: `8000`
- Container port: `8000`
- Bind mounts for development:
  - `./docs:/app/docs:ro`
  - `./index:/app/index`
  - `./logs:/app/logs`
- Environment loaded from `.env`.

## `/health` Contract

Initial response:

```json
{
  "status": "ok",
  "app_env": "docker",
  "index_loaded": false,
  "n_chunks": 0,
  "logging_writable": true
}
```

`index_loaded` becomes true in later phases after ingestion creates index files.

## Acceptance Checks

Local test:

```bash
pytest tests/test_health.py
```

Docker Desktop build and run:

```bash
docker compose build
docker compose up api
```

Health check:

```bash
curl http://localhost:8000/health
```

Expected:

- Docker image builds successfully.
- API starts without an OpenAI key.
- `/health` returns `status=ok`.
- Test passes.

## Out of Scope for This Phase

- PDF parsing.
- Retrieval.
- OpenAI calls.
- Safety handling.
- Kubernetes manifests.
