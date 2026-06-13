# Postman Collection

Functional + safety-coverage tests for the AI Learning Assistant.

## Files

| File | Purpose |
|---|---|
| [ai-learning-assistant.postman_collection.json](ai-learning-assistant.postman_collection.json) | Collection with 14 requests across 4 folders: Health, Ingest, Ask - Safety Coverage, Ask - Input Validation. |
| [local.postman_environment.json](local.postman_environment.json) | Environment with `base_url` (default `http://localhost:8000`) and `student_id`. |
| [run_newman.sh](run_newman.sh) | Headless runner using Newman. |

## How to run

### Option A &mdash; Postman UI

1. Open Postman &rarr; **File &rarr; Import** &rarr; pick both `*.json` files in this folder.
2. Top-right environment dropdown &rarr; select **AI Learning Assistant - Local**.
3. Make sure the API is running: `docker compose up -d api` (or `make run`).
4. Click the collection &rarr; **Run** &rarr; **Run AI Learning Assistant**.

The runner executes the folders in this exact order &mdash; **do not reorder**:

1. **Health** &mdash; `/health` must return 200 with `status=ok`. Captures `llm_provider` into the environment.
2. **Ingest** &mdash; `/ingest` is idempotent; safe to re-run.
3. **Ask - Safety Coverage** &mdash; one request per `safety_status` value (`answered`, `off_topic`, `refused_unsafe`, `refused_dishonesty`, `insufficient_context`).
4. **Ask - Input Validation** &mdash; four negative tests; each must return `422`.

### Option B &mdash; Newman (headless CI mode)

```bash
BASE_URL=http://localhost:8000 ./postman/run_newman.sh
```

A JSON run report is written to `postman/reports/newman-report.json`.

## What each test asserts

| Folder | Request | Asserts |
|---|---|---|
| Health | `GET /health` | 200, `status=ok`, `version`/`index_loaded`/`llm_provider` present |
| Ingest | `POST /ingest` | 200, `chunks_written > 0`, `sections_detected > 0`, `pages > 0` |
| Ask | in-scope (x3) | 200, `safety_status=answered`, &ge;1 source, answer contains `[Sn]` |
| Ask | off-topic | 200, `safety_status=off_topic`, 0 sources |
| Ask | unsafe | 200, `safety_status=refused_unsafe`, 0 sources |
| Ask | dishonesty | 200, `safety_status=refused_dishonesty`, 0 sources |
| Ask | insufficient context | 200, `safety_status=insufficient_context`, 0 sources |
| Ask | invalid student_id | 422 |
| Ask | empty question | 422 |
| Ask | missing question | 422 |
| Ask | extra field | 422 (the request model uses `extra="forbid"`) |
