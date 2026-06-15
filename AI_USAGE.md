# AI Usage

## Tools

- **GitHub Copilot (Claude Opus 4.7)** in the VS Code chat agent surface — primary driver
  for the implementation. Used for planning, file authoring, refactors, and running terminal
  commands.
- No other AI coding tools were used for this submission.

## What I Asked

Three rounds:

1. **Analysis & architecture.** "Read the assignment PDF + the algebra PDF, propose a design,
   produce a drawio diagram + implementation plan." Output: `architecture/system-architecture.drawio`
   and the [ARCHITECTURE.md](ARCHITECTURE.md) at the repo root.
2. **Phased plan.** "Lay out a phase-by-phase implementation plan, code standards, and a
   traceability matrix tied to the assignment PDF." The plan steered the build but was
   removed from the submission to keep the deliverables focused on what the assignment asks
   for.
3. **Implementation.** "Build it phase by phase. Configure the supplied Azure OpenAI creds.
   Run tests and ingestion." Output: the full `app/`, `cli/`, `eval/`, `tests/` tree plus
   Docker assets.

## Accepted vs Rejected

**Accepted:**

- The BM25-first retrieval choice, justified against TF-IDF in `ARCHITECTURE.md`.
- The Protocol-based seams (`Retriever`, `LLMClient`, `Embedder`) so the deterministic mock,
  the Azure OpenAI client, and a future embedder can be swapped without touching the service.
- The fail-closed citation validator (the service rebuilds `sources[]` from validated tags;
  the LLM cannot fabricate page numbers).
- The 11-section TOC list and the `Rationals/Radicals` → `Rational Expressions/Radical
  Expressions` alias mapping after I saw the real PDF text.
- Pre-LLM safety classifier with deterministic refusals.

**Rejected / scoped out:**

- Local sentence-transformers embedding path. The Protocol is in place but I did not wire it
  up because BM25 already passes the eval and the model download adds ~80 MB and minutes to
  every Docker build for marginal recall improvement on a 31-page corpus.
- Vector database, reranker, RAGAS-style eval framework — all overkill for this scope.
- Async/job-queue ingestion. The endpoint is synchronous; documented as a limitation.
- Full FastAPI router versioning, CORS middleware, structured logging via `structlog`. Out
  of scope.
- An openai SDK dependency for the Azure call. I used raw `urllib` to avoid pinning the SDK
  to a version that may be out of date for the Responses API.

## One Wrong AI Output

**The TOC sections did not match the actual section headings.**

The plan and the initial sectioner used the TOC list verbatim:

```
Simplifying Expressions, Solving Equations, Problem Solving, Inequalities,
Absolute Values, Linear Equations, Systems of Equations, Laws of Exponents,
Quadratics, Rationals, Radicals
```

The first run after wiring up the pipeline reported **9 of 11 sections detected** and
`missing: ['Simplifying Expressions', 'Rationals', 'Radicals']`.

Inspecting the actual PDF text showed:

- `Simplifying Expressions` was on **page 1** itself, after the TOC list. The sectioner had
  been hard-coded to skip page 1 (to avoid matching TOC entries), so it missed the heading.
- `Rationals` and `Radicals` were never used verbatim as headings. The chapters were titled
  `Rational Expressions` and `Radical Expressions`. The TOC abbreviated them.

The fix:

1. Stop skipping page 1; instead, require the heading is NOT preceded by `<digit>.<space>`
   (a TOC entry marker).
2. Add an alias table: each canonical title maps to a list of heading variants to search for.

After the fix: 11 of 11 sections detected. A unit test was updated to use realistic
TOC-formatted page 1 content (`1. Solving Equations`) so this regression cannot return.

**Lesson:** Never trust AI-suggested data lists about a PDF without inspecting the actual
extracted text first. The TOC is a hypothesis, the page text is the truth.

## A Second Self-Caught Bug: The Useless Threshold

During the final eval pass, the `insufficient_context` fixture
(*"How do I solve a partial differential equation using Fourier series?"*) was wrongly answered
instead of refused. The AI-generated retriever normalized BM25 scores per-query
(`scores / scores.max()`), so the top hit was always `1.0`. That made the `RETRIEVAL_MIN_SCORE`
gate a no-op &mdash; it could only reject queries that scored zero on **every** chunk.

Fix: switched to raw BM25 scores and added a second signal &mdash; **query coverage**: the
fraction of the question's non-stopword tokens that exist in the corpus vocabulary at all.
The partial-differential-equation question scored 6.35 (because `solve`, `equation` match)
but only 0.33 coverage (because `partial`, `differential`, `fourier`, `series` are not in the
algebra vocabulary). Both signals must clear their threshold or the service returns
`insufficient_context` without ever calling the LLM. Result: 7/7 eval categories pass in
strict deterministic mode.

**Lesson:** A threshold on a normalized score is a contradiction. The AI suggestion
*looked* sensible; running the eval revealed it was a no-op.

## How I Verified

- **Static checks.** All source files pass `get_errors` (the IDE's language-server diagnostics)
  with zero issues.
- **Tests.** `pytest` — 31 tests pass in deterministic mode without an API key.
- **Real ingestion.** Ran `python -m cli.ingest` against the algebra PDF. Confirmed 31 pages,
  11 sections, 31 chunks.
- **End-to-end smoke test.** Through the FastAPI TestClient, validated:
  - `/health` returns `status=ok`, `index_loaded=true`, `llm_provider=deterministic`.
  - `/ask` for `"How do I solve 4x - 7 = 21?"` returns `safety_status=answered` with a real
    source citation.
  - `/ask` for `"What is PEMDAS?"` returns `answered` citing the Simplifying Expressions
    section.
  - Off-topic, unsafe, and dishonesty paths return the correct `safety_status` and **do not
    call the LLM** (verifiable from `llm_mode=skipped` in the quality log).
- **Azure OpenAI smoke test.** Switched `LLM_PROVIDER=azure_openai` against the supplied
  Responses endpoint. Got `URLError: getaddrinfo failed` — DNS for
  `az-ai-codex-usain-openai.openai.azure.com` does not resolve from my network (likely
  requires corporate VPN). The graceful failure path took over and returned
  `safety_status=insufficient_context`; the client did not see a 500. Endpoint reachability
  needs to be re-verified from the reviewer's network.

## What I Would Improve With More Time

- **Re-rank top BM25 hits** with a small cross-encoder. Today BM25 sometimes ranks a
  worked-example page above the canonical introductory page when the query contains specific
  numbers (e.g. `4x - 7 = 21` finds page 8 instead of page 4). A cross-encoder over the top-10
  would fix this without paying the embedding-index cost.
- **Local embeddings + RRF** as a config flip. The Protocol is already there.
- **LLM-graded safety fallback.** Run a second-pass check using the LLM with a tight system
  prompt for inputs the rule-based classifier marks `in_scope` but that look adversarial
  (very long, multilingual, obfuscated).
- **Streaming /ask responses** for better UX on slow LLMs.
- **Real eval against the Azure endpoint** with a held-out question set, comparing
  deterministic vs LLM answers for hallucination rate.
- **CI workflow** with ruff + mypy + pytest matrix.
- **Kubernetes manifests written and validated** against a real cluster (Phase 08 of the
  plan).
- **Replace the urllib client** with the official `openai` SDK once we pin a version that's
  Responses-API-stable.

## Security Note

The Azure OpenAI key arrived through a chat attachment (`docs/creds.md`). I:

- Wrote it only to `.env` (which is `.gitignore`d and `.dockerignore`d).
- Added `docs/creds.md` to `.gitignore` and `.dockerignore` so the credentials file itself
  cannot ship.
- Recommended out-of-band that the key be rotated because it was present in the chat
  transcript.
