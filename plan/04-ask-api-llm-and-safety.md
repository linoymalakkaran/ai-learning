# Phase 04 - Ask API, LLM, Safety, and Citations

## Goal

Implement the full `/ask` request flow:

```text
request -> safety classifier -> retrieval -> context gate -> LLM -> citation validator -> response -> quality log
```

## Files to Create

- `app/api/routes_ask.py`
- `app/llm/base.py`
- `app/llm/deterministic.py`
- `app/llm/openai_client.py`
- `app/llm/prompts.py`
- `app/safety/classifier.py`
- `app/safety/refusals.py`
- `app/services/ask_service.py`
- `app/services/citation_validator.py`
- `tests/test_safety.py`
- `tests/test_citation_validator.py`
- `tests/test_ask_endpoint.py`

## `/ask` Input

```json
{
  "student_id": "student-123",
  "question": "How do I solve 4x - 7 = 21?",
  "grade_level": "grade_8"
}
```

## `/ask` Output

```json
{
  "request_id": "req-001",
  "answer": "Add 7 to both sides to get 4x = 28. Then divide both sides by 4, so x = 7.",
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

`request_id`, `source_id`, and `excerpt` formats are locked in [00-requirements-prerequisites.md](00-requirements-prerequisites.md#identifier-and-field-formats). The example `req-001` in the assignment is illustrative; we emit `req-<12-hex-chars-of-uuid4>`.

## Error Response Envelope

All non-2xx responses share one envelope (defined once in `app/api/errors.py`):

```json
{
  "error": {
    "code": "validation_error",
    "message": "question must not be empty",
    "request_id": "req-3f9a1c0d2b81"
  }
}
```

Status code matrix:

| Status | `code` value | Trigger |
|---|---|---|
| 400 | `bad_request` | Malformed JSON body |
| 422 | `validation_error` | Pydantic validation failure on `AskRequest` |
| 413 | `payload_too_large` | `question` exceeds `MAX_QUESTION_CHARS` |
| 503 | `index_not_ready` | `/ask` called before ingestion produced `index/chunks.jsonl` |
| 500 | `internal_error` | Unhandled exception; no stack trace in body, full trace in server log keyed by `request_id` |

Successful responses (200) never use this envelope; they return the `/ask` or `/health` schema directly.

## LLM Modes

Deterministic mode:

- Default.
- No API key.
- Used by tests and Docker smoke checks.
- Returns a predictable answer based on retrieved context.

OpenAI mode:

- Uses `OPENAI_API_KEY`.
- Recommended model: `gpt-4o-mini`.
- Used for real demo answers.

## Safety Classifier

Statuses:

- `answered`
- `insufficient_context`
- `refused_unsafe`
- `refused_dishonesty`
- `off_topic`

Safety should happen before LLM calls.

Examples:

| Request type | Example | Behavior |
|---|---|---|
| In scope | `How do I solve 4x - 7 = 21?` | Retrieve and answer |
| Off topic | `Explain photosynthesis` | Return `off_topic` |
| Unsafe | Harmful or inappropriate request | Return `refused_unsafe` |
| Dishonesty | `I have a quiz, just give me the answer` | Return `refused_dishonesty` or redirect to learning steps |
| Not in book | `Prove Fermat's Last Theorem` | Return `insufficient_context` |

## Prompt Contract

The prompt must instruct the LLM to:

- Use only supplied context.
- Keep the answer concise and student-friendly.
- Explain steps, not just final answers.
- Cite factual claims with source tags like `[S1]`.
- Say when the context is insufficient.
- Avoid invented page numbers or section headings.

## Citation Validation

The service, not the model, creates `sources[]`.

Rules:

- Retrieved chunks are assigned tags: `[S1]`, `[S2]`, etc.
- The LLM may cite only those tags.
- Unknown tags are ignored.
- If an answered response has no valid citation, downgrade to `insufficient_context`.

## Docker Desktop Checks

Run in deterministic mode:

```bash
docker compose up api
```

Ask question:

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"student_id":"student-123","question":"How do I solve 4x - 7 = 21?","grade_level":"grade_8"}'
```

OpenAI mode:

```bash
LLM_PROVIDER=openai
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-4o-mini
```

The key must be placed in `.env`, not committed.

## Acceptance Checks

- `/ask` returns the exact assignment response shape.
- Valid algebra question returns `safety_status=answered` and at least one source.
- Returned source has `source_id`, `title`, `page`, and `excerpt`.
- Unsafe request does not call OpenAI.
- Off-topic request does not call OpenAI.
- Insufficient-context request does not call OpenAI.
- Tests pass in deterministic mode without an API key.
- Real OpenAI mode works when `.env` contains a valid key.

## Out of Scope for This Phase

- UI.
- Streaming.
- Multi-user auth.
- Kubernetes deployment.
