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

| Group | Requests | Assertions |
|---|---|---|
| **Health** | `GET /health` | 200, `status=ok`, version present, `index_loaded=true`, `llm_provider` matches enum (`deterministic\|azure_openai`), `X-Request-Id` response header matches `req-[a-f0-9]{12}`, `Content-Type: application/json` |
| **Ingest happy path** | `POST /ingest {}` | 200 + all four response fields present |
| **Ingest negatives** | invalid `pdf_path`, extra field | 400 `bad_request`, 422 `validation_error`, error envelope correct |
| **Ask &mdash; safety** | 7 categories | 200 + correct `safety_status`; for `answered` also: `[Sn]` citation tag, `source_id` matches `<file>#page=<n>`, `request_id` in body matches `X-Request-Id` header |
| **Ask &mdash; input validation** | 8 bad payloads | each returns 422 + `validation_error` envelope: invalid student_id, oversized student_id (>64), empty question, oversized question (>MAX_QUESTION_CHARS), missing field, extra field, invalid `grade_level` enum, malformed JSON |
| **HTTP negatives** | unknown route, wrong method | 404 + envelope, 405 |
| **Observability** | `logs/quality.jsonl` | file grew during the run; last line contains `request_id`, `student_id`, `safety_status`, `total_ms`, `question_hash` |

Total: **69 assertions across 26 requests**.

> **Note on `LLM_PROVIDER`.** Three of the seven `/ask` safety cases require an `answered`
> response. When the container is started with `LLM_PROVIDER=azure_openai` from `.env` but the
> Azure OpenAI endpoint is unreachable from the host (e.g. corp network without VPN), the
> service gracefully degrades every `answered` case to `insufficient_context`. To validate the
> full pipeline locally, layer the deterministic override:
>
> ```bash
> docker compose -f docker-compose.yml -f shell-test/docker-compose.deterministic.yml up -d api
> ```

Exit codes: `0` on full pass, `1` on any assertion failure, `2` on setup
error (curl missing or server not reachable within `WAIT_SECONDS`,
default `30`).
