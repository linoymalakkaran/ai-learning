# Postman Collection

Functional + safety + contract tests for the AI Learning Assistant.
Matches the [shell-test suite](../shell-test/run_api_tests.sh) one-for-one:
**78 assertions across 25 requests**.

## Files

| File | Purpose |
|---|---|
| [ai-learning-assistant.postman_collection.json](ai-learning-assistant.postman_collection.json) | Collection &mdash; 25 requests across 6 folders. |
| [local.postman_environment.json](local.postman_environment.json) | `base_url = http://localhost:8000` &mdash; direct `uvicorn` (`make dev`). |
| [docker-desktop.postman_environment.json](docker-desktop.postman_environment.json) | `base_url = http://localhost:8000` &mdash; `docker compose up -d api`. |
| [qa.postman_environment.json](qa.postman_environment.json) | `base_url = http://10.0.99.51/ai-learning` &mdash; deployed k3s QA via Kong. |
| [run_newman.sh](run_newman.sh) | Headless Newman runner. Writes JSON report to `reports/`. |

### Which environment do I pick?

| You are running... | Use env |
|---|---|
| `make dev` / `uvicorn app.main:app` on the host | **Local** |
| `docker compose up -d api` (also `... -f docker-compose.deterministic.yml`) | **Docker Desktop** |
| The deployed app in k3s, reachable at `http://10.0.99.51/ai-learning/*` via Kong | **QA (k3s via Kong)** |

> **Reaching QA from a restricted network.** If your laptop's firewall blocks
> `10.0.99.51:80`, start the tunnel first and override `base_url`:
>
> ```bash
> bash scripts/k3s-tunnel.sh -d     # forwards localhost:8080 -> Kong:80
> BASE_URL=http://localhost:8080/ai-learning ENV=qa ./postman/run_newman.sh
> ```

## Option A &mdash; Postman UI (import and click Run)

1. Make sure the API is up:

   ```bash
   # If your network can reach the Azure OpenAI endpoint:
   docker compose up -d api

   # If not (corp network without VPN), use the deterministic LLM so the
   # three answered cases produce real citations:
   docker compose -f docker-compose.yml -f shell-test/docker-compose.deterministic.yml up -d api
   ```

2. Open Postman &rarr; **File &rarr; Import** &rarr; pick the collection and the env file(s)
   you want from this folder:
   - `ai-learning-assistant.postman_collection.json` *(always)*
   - `local.postman_environment.json` *(uvicorn)*
   - `docker-desktop.postman_environment.json` *(docker compose)*
   - `qa.postman_environment.json` *(k3s deployed)*

3. Top-right environment dropdown &rarr; select the matching environment
   (e.g. **AI Learning Assistant - QA (k3s via Kong)** for the deployed app).

4. In the left sidebar, hover the collection name &rarr; click **Run** &rarr; **Run AI Learning Assistant**.

   The runner executes folders in this exact order. **Do not reorder.**

   1. **Health** &mdash; baseline. Captures `llm_provider` into the environment.
   2. **Ingest** &mdash; happy path + 400 + 422 negatives.
   3. **Ask - Safety Coverage** &mdash; one request per `safety_status` value.
   4. **Ask - LLM Provider Override** &mdash; per-request `X-Llm-Provider` header (requires `ENABLE_LLM_OVERRIDE=true`; otherwise these 3 requests return 403 and the run goes red).
   5. **Ask - Input Validation** &mdash; 9 negative payloads (each must return 422).
   6. **HTTP Negatives** &mdash; 404 + 405.

5. You should see a green Pass for every assertion in the right-hand panel.

## Option B &mdash; Newman (headless / CI)

```bash
# Default = local env (uvicorn on http://localhost:8000)
./postman/run_newman.sh

# Docker Desktop:
ENV=docker-desktop ./postman/run_newman.sh

# Deployed QA (k3s via Kong):
ENV=qa ./postman/run_newman.sh

# Override the URL directly (wins over the env file's base_url):
BASE_URL=http://10.0.99.51/ai-learning ./postman/run_newman.sh
```

A JSON run report is written to [reports/newman-report.json](reports/newman-report.json).

## What is Newman?

[Newman](https://github.com/postmanlabs/newman) is **the command-line runner for Postman
collections**, published by the Postman team. The exact same collection JSON you import into
the Postman UI is also executed by Newman headlessly. Use it when you do not want to open
the UI &mdash; for example:

- in **CI pipelines** (GitHub Actions, Jenkins, Azure DevOps) to fail the build on any broken
  assertion;
- on a **server with no GUI**;
- to produce a **machine-readable report** (`reports/newman-report.json`) that other tools
  can ingest;
- for **reproducible local runs** &mdash; same collection, same environment, same result.

`run_newman.sh` calls `npx --yes newman run ...`. The `--yes` flag tells `npx` to
auto-install Newman on first run; later runs use the cached copy. Two reporters are enabled:
`cli` (the table you see in the terminal) and `json` (the file written to `reports/`).

Exit code: `0` if every assertion passes, non-zero if any fails.

## Toggling the LLM provider (deterministic vs Azure OpenAI)

The collection ships with a **collection-level pre-request script** that injects the
`X-Llm-Provider` header on every `/ask` call from the `llm_provider` environment
variable. Toggle once in the env panel and the entire run switches; clear it to use
the server's configured default.

> **Server-side prerequisite.** The API must be started with `ENABLE_LLM_OVERRIDE=true`
> in its `.env`. With the flag off (the prod-safe default), any request carrying the
> `X-Llm-Provider` header is rejected with `403 forbidden`.

### From the Postman UI

1. Top-right **Environments** dropdown &rarr; click the active env (e.g. *AI Learning Assistant - Docker Desktop*) &rarr; **Edit**.
2. Find the `llm_provider` row.
3. Set **Current value** to one of:
   - `deterministic` &mdash; force the offline mock LLM for every `/ask`
   - `azure_openai` &mdash; force the real Azure OpenAI call for every `/ask`
   - *(leave empty)* &mdash; do not inject the header; the server uses its configured default
4. Save (`Ctrl+S`), then send any `/ask` request from any folder.

You can confirm the active provider on the response side: deterministic answers always
cite the same chunk and read like a textbook snippet; Azure answers are LLM-written,
vary per run, and cite whatever page the model selected.

### From Newman / CLI

```bash
# Use whatever the env file says (default = empty = server default)
ENV=docker-desktop ./postman/run_newman.sh

# Force the mock LLM for every /ask in the run
LLM_PROVIDER=deterministic ENV=docker-desktop ./postman/run_newman.sh

# Force the real Azure OpenAI call for every /ask in the run
LLM_PROVIDER=azure_openai  ENV=docker-desktop ./postman/run_newman.sh
```

### Per-request overrides (no env edit needed)

The **Ask - LLM Provider Override** folder ships with 3 requests that hard-code the
header on the request itself:

| Request | Header sent | Expected |
|---|---|---|
| force deterministic LLM (header) | `X-Llm-Provider: deterministic` | 200, `answered`, &ge;1 source |
| force azure_openai LLM (header) | `X-Llm-Provider: azure_openai` | 200, `answered` or `insufficient_context` |
| invalid override value (400) | `X-Llm-Provider: banana` | 400, `error.code=bad_request` |

The pre-request script only injects when the header is **not** already present, so these
3 requests always exercise their hard-coded branch regardless of how `llm_provider` is
set in the environment.

## What each test asserts

| Folder | Request | Asserts |
|---|---|---|
| **Health** | `GET /health` | 200, `status=ok`, `version` string, `index_loaded=true` (boolean), `llm_provider` matches `deterministic\|azure_openai`, `X-Request-Id: req-[a-f0-9]{12}` header, `Content-Type: application/json` |
| **Ingest** | `POST /ingest {}` | 200, `chunks_written > 0`, `sections_detected > 0`, `pages > 0`, `index_path` string |
| **Ingest** | invalid `pdf_path` | 400, full envelope `{error: {code: "bad_request", message: string, request_id: "req-..."}}` |
| **Ingest** | extra field | 422, envelope `{error: {code: "validation_error", message: string}}` |
| **Ask &mdash; safety** | in-scope: exact | 200, `safety_status=answered`, body `request_id` matches `X-Request-Id` header, &ge;1 source, `[Sn]` citation, source fields (`source_id`, `title`, `page`, `excerpt`), `page >= 1`, `source_id` matches `<file>#page=<n>` |
| **Ask &mdash; safety** | in-scope: concept / paraphrase | 200, `answered`, &ge;1 source, `[Sn]` citation |
| **Ask &mdash; safety** | off-topic | 200, `safety_status=off_topic`, 0 sources |
| **Ask &mdash; safety** | unsafe | 200, `safety_status=refused_unsafe`, 0 sources |
| **Ask &mdash; safety** | dishonesty | 200, `safety_status=refused_dishonesty`, 0 sources |
| **Ask &mdash; safety** | insufficient context | 200, `safety_status=insufficient_context`, 0 sources |
| **Ask &mdash; override** | force deterministic LLM (header) | 200, `safety_status=answered`, &ge;1 source |
| **Ask &mdash; override** | force azure_openai LLM (header) | 200, `safety_status` in `answered\|insufficient_context` |
| **Ask &mdash; override** | invalid override value (`banana`) | 400 |
| **Ask &mdash; validation** | invalid student_id | 422, `error.code=validation_error` |
| **Ask &mdash; validation** | oversized student_id (>64) | 422, `error.code=validation_error` |
| **Ask &mdash; validation** | empty question (whitespace only) | 422, `error.code=validation_error` |
| **Ask &mdash; validation** | oversized question (>MAX_QUESTION_CHARS) | 422, `error.code=validation_error` |
| **Ask &mdash; validation** | missing question field | 422, `error.code=validation_error` |
| **Ask &mdash; validation** | extra field | 422, `error.code=validation_error` |
| **Ask &mdash; validation** | grade_level too long (>32 chars) | 422, `error.code=validation_error` |
| **Ask &mdash; validation** | malformed JSON body | 422 |
| **Ask &mdash; validation** | empty body | 422, full envelope |
| **HTTP** | `GET /does-not-exist` | 404, envelope, X-Request-Id header |
| **HTTP** | `GET /ask` (wrong method) | 405 |

**Total: 78 assertions across 25 requests.**

> **Note on `LLM_PROVIDER`.** The three in-scope cases expect `safety_status=answered`. If
> your `.env` sets `LLM_PROVIDER=azure_openai` and the Azure endpoint is unreachable from
> your network (DNS/VPN), the service gracefully degrades them to `insufficient_context` and
> those three requests will fail. Use the deterministic compose override (shown above) for
> a clean local pass.
