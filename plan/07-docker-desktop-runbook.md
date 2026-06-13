# Phase 07 - Docker Desktop Runbook

## Goal

Validate the whole application inside Docker Desktop before any Kubernetes work starts.

This is the main local demo path.

## Expected Files Before This Phase

- `Dockerfile`
- `docker-compose.yml`
- `.dockerignore`
- `.env.example`
- Application source under `app/`
- CLI under `cli/`
- Tests under `tests/`
- Eval under `eval/`

## Local `.env` Example

Create `.env` locally from `.env.example`.

Deterministic mode:

```env
APP_ENV=docker
LLM_PROVIDER=deterministic
INDEX_DIR=index
LOG_DIR=logs
```

OpenAI mode:

```env
APP_ENV=docker
LLM_PROVIDER=openai
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-4o-mini
INDEX_DIR=index
LOG_DIR=logs
```

Do not commit `.env`.

## Docker Commands

Build:

```bash
docker compose build
```

Ingest:

```bash
docker compose run --rm api python -m cli.ingest "docs/A Quick Algebra Review.pdf"
```

Run API:

```bash
docker compose up api
```

Health:

```bash
curl http://localhost:8000/health
```

Ask:

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"student_id":"student-123","question":"How do I solve 4x - 7 = 21?","grade_level":"grade_8"}'
```

Tests:

```bash
docker compose run --rm api pytest
```

Eval:

```bash
docker compose run --rm api python -m eval.run_eval
```

## PowerShell Notes

PowerShell can use `Invoke-RestMethod`:

```powershell
Invoke-RestMethod http://localhost:8000/health
```

For `/ask`, use a JSON body variable:

```powershell
$body = @{
  student_id = "student-123"
  question = "How do I solve 4x - 7 = 21?"
  grade_level = "grade_8"
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri http://localhost:8000/ask `
  -Method Post `
  -ContentType "application/json" `
  -Body $body
```

## Docker Desktop Acceptance Criteria

- Image builds from scratch.
- Ingestion runs inside the container.
- Index files appear on the host under `index/`.
- API starts with deterministic mode and no API key.
- `/health` returns `index_loaded=true` after ingestion.
- `/ask` returns an answer and source citation.
- Tests pass inside Docker.
- Eval passes inside Docker.
- OpenAI mode works when `.env` contains a valid key.

## Troubleshooting

| Problem | Likely cause | Fix |
|---|---|---|
| `/health` shows `index_loaded=false` | Ingestion not run or wrong mount | Run ingest command and check `index/` |
| OpenAI request fails | Missing or invalid key | Check `.env`, do not quote key incorrectly |
| Container cannot find PDF | Compose mount or path issue | Confirm `./docs:/app/docs:ro` |
| Logs not created | Missing write mount | Confirm `./logs:/app/logs` |
| Local embeddings slow | Model download | Use `EMBEDDING_PROVIDER=none` for BM25-only |
