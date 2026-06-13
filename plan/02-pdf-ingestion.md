# Phase 02 - PDF Ingestion

## Goal

Build a repeatable ingestion pipeline for [../docs/A Quick Algebra Review.pdf](../docs/A%20Quick%20Algebra%20Review.pdf) that preserves page references and section titles.

Pipeline:

```text
PDF -> pages -> sections -> chunks -> chunks.jsonl
```

BM25 and embedding index files are created in Phase 03.

## Files to Create

- `app/ingest/parser.py`
- `app/ingest/sectioner.py`
- `app/ingest/chunker.py`
- `app/ingest/pipeline.py`
- `app/retrieval/store.py` initial chunk store helpers
- `cli/ingest.py`
- `tests/test_parser.py`
- `tests/test_sectioner.py`
- `tests/test_chunker.py`

## PDF Parsing Approach

Use `pypdf` because the assignment says the PDF is mostly digital text.

Parser output:

```python
class PageText(BaseModel):
    page: int
    text: str
```

Rules:

- Page numbers are 1-indexed.
- Preserve original page mapping even when text is noisy.
- Normalize repeated whitespace.
- Do not remove math examples or answer boxes.
- Document extraction limitations in `ARCHITECTURE.md` later.

## Section Detection

Use the table of contents on page 1 as anchors:

1. Simplifying Expressions
2. Solving Equations
3. Problem Solving
4. Inequalities
5. Absolute Values
6. Linear Equations
7. Systems of Equations
8. Laws of Exponents
9. Quadratics
10. Rationals
11. Radicals

Each chunk should carry the nearest section title.

## Chunking Rules

Recommended defaults:

- Target size: about 500 tokens or 2200 characters.
- Overlap: about 80 tokens or 350 characters.
- Do not cross section boundaries.
- Keep page number and section title on every chunk.
- Excerpt should be generated from chunk text later, not stored as a separate source of truth.

Chunk shape:

```python
class Chunk(BaseModel):
    id: str
    source_file: str
    page: int
    section: str
    text: str
    char_start: int
    char_end: int
```

## Excerpt and source_id Generation

Both `Source.excerpt` and `Source.source_id` are derived from chunk metadata at response time. They are not stored as separate fields in `chunks.jsonl`. Rules (locked here so Phase 04 implementation has no ambiguity):

- `source_id = f"{chunk.source_file}#page={chunk.page}"`. Example: `A Quick Algebra Review.pdf#page=4`.
- `excerpt = first_sentence(chunk.text)`. If the first sentence exceeds 240 characters, truncate at 240 chars on a word boundary and append `...`. If the chunk text has no sentence delimiter within 240 chars, take the first 240 chars + `...`.
- Excerpts must be derived from the **retrieved** chunk text only, never from the LLM output. This is what prevents fabricated quotes.
- `title = chunk.section`. If `chunk.section` is empty (sectioner missed it), fall back to the literal string `"Unsectioned"` and log a `WARNING`.

These rules align with the formats locked in [00-requirements-prerequisites.md](00-requirements-prerequisites.md#identifier-and-field-formats).

## Ingestion Interfaces

Required at minimum:

```bash
python -m cli.ingest "docs/A Quick Algebra Review.pdf"
```

Optional API:

```http
POST /ingest
Content-Type: application/json

{"pdf_path": "docs/A Quick Algebra Review.pdf"}
```

## Docker Desktop Checks

Run ingestion inside the container:

```bash
docker compose run --rm api python -m cli.ingest "docs/A Quick Algebra Review.pdf"
```

Expected generated file:

```text
index/chunks.jsonl
```

## Acceptance Checks

- Ingestion produces non-empty chunks.
- All chunks have `source_file`, `page`, `section`, and `text`.
- At least 11 sections are detected or explicitly reported.
- Page 4 content maps to `Solving Equations`.
- `pytest tests/test_parser.py tests/test_sectioner.py tests/test_chunker.py` passes.
- Running ingestion from Docker writes files to the host `index/` folder through the Compose mount.

## Out of Scope for This Phase

- Ranking chunks.
- Calling OpenAI.
- Returning answers.
- Kubernetes deployment.
