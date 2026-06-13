# Shell API Test Suite

Curl-based end-to-end tests for the AI Learning Assistant. No Python or
Node dependencies &mdash; only `bash` and `curl`.

## Files

| File | Purpose |
|---|---|
| [run_api_tests.sh](run_api_tests.sh) | Main entrypoint. Waits for the server, then walks every endpoint. |
| [lib.sh](lib.sh) | Reusable helpers: `_http`, `assert_status`, `assert_json_contains`, counters, summary. |

## How to run

1. Start the API (either way works):

   ```bash
   docker compose up -d api          # containerised
   # OR
   uvicorn app.main:app --port 8000  # local
   ```

2. Run the suite:

   ```bash
   BASE_URL=http://localhost:8000 ./shell-test/run_api_tests.sh
   ```

## What it covers

| Group | Requests | Asserts |
|---|---|---|
| Health | `GET /health` | 200, `status=ok`, version/index_loaded/llm_provider present |
| Ingest | `POST /ingest` | 200, `chunks_written`/`sections_detected`/`pages`/`index_path` present |
| Ask &mdash; safety | `POST /ask` &times; 7 categories | 200 + correct `safety_status`; `[Sn]` citation tag for answered |
| Ask &mdash; validation | `POST /ask` &times; 4 bad payloads | each returns `422` |

Exit codes: `0` on full pass, `1` on any assertion failure, `2` on setup
error (curl missing or server not reachable within `WAIT_SECONDS`,
default `30`).
