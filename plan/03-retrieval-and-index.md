# Phase 03 - Retrieval and Index

## Goal

Create retrieval over ingested chunks so `/ask` can find relevant textbook context.

Primary implementation: BM25.

Optional enhancement: local embeddings behind an interface.

## What BM25 Means

BM25 is a keyword ranking algorithm used by search engines. It scores how well a document matches a query based on matching terms, term frequency, document length, and term rarity.

It is useful here because algebra questions often contain exact terms and symbols:

- `solve`
- `equation`
- `4x - 7 = 21`
- `PEMDAS`
- `quadratic`

BM25 does not deeply understand meaning, so it may miss paraphrases. That is why embeddings are an optional enhancement.

## Why BM25 and Not TF-IDF

The assignment lists TF-IDF, BM25, embeddings, hybrid, and vector databases as acceptable. We pick BM25 over plain TF-IDF because:

- BM25 is essentially TF-IDF with two improvements: term-frequency saturation (so 50 occurrences of `equation` do not dominate a 5-occurrence document) and length normalization (so a long page does not unfairly rank higher just because it contains more words).
- Both are local, deterministic, and require no model download. Their installation footprint is identical.
- BM25 is the default in mature search engines (Elasticsearch, Lucene) for these reasons. Picking it costs us nothing and gives strictly better ranking on heterogeneous chunk lengths, which the algebra textbook has.
- Trade-off acknowledged: neither captures paraphrase. That is why `EMBEDDING_PROVIDER=local` is available as an optional enhancement.

## Files to Create

- `app/retrieval/bm25.py`
- `app/retrieval/hybrid.py`
- `app/retrieval/embedder.py`
- `app/retrieval/store.py` complete implementation
- `tests/test_retriever.py`

## Index Files

Required:

- `index/chunks.jsonl`
- `index/bm25.pkl`

Optional:

- `index/embeddings.npy`
- `index/embedding_metadata.json`

These files are generated artifacts and should not be committed unless we decide otherwise.

## Retrieval Interface

```python
class RetrievalResult(BaseModel):
    chunk: Chunk
    score: float
    rank: int

class Retriever(Protocol):
    def search(self, query: str, top_k: int) -> list[RetrievalResult]: ...
```

## BM25 Implementation

Use `rank-bm25`.

Tokenization should be simple and deterministic:

- Lowercase text.
- Preserve algebra-like tokens where practical.
- Split on whitespace and punctuation.
- Keep numbers and variable terms like `4x`.

## Optional Embeddings

If enabled:

- Provider: local sentence-transformers.
- Model: `sentence-transformers/all-MiniLM-L6-v2`.
- No API key required.
- Larger Docker image or first-run model download expected.

If disabled:

- `EMBEDDING_PROVIDER=none`.
- Hybrid retriever uses BM25 only.

## Ranking Strategy

Recommended initial mode:

```text
BM25 top-k -> score normalize -> threshold gate
```

Optional hybrid mode:

```text
BM25 top-k + embedding top-k -> Reciprocal Rank Fusion -> final top-k
```

## Insufficient Context Gate

If top score is below `RETRIEVAL_MIN_SCORE`, `/ask` should not call the LLM.

Expected response status:

```json
{"safety_status": "insufficient_context"}
```

## Docker Desktop Checks

Build index inside Docker:

```bash
docker compose run --rm api python -m cli.ingest "docs/A Quick Algebra Review.pdf"
```

Run retrieval test inside Docker:

```bash
docker compose run --rm api pytest tests/test_retriever.py
```

## Acceptance Checks

- Query `How do I solve 4x - 7 = 21?` retrieves a chunk from `Solving Equations`, around page 4.
- Query `What is PEMDAS?` retrieves `Order of Operations` or `Simplifying Expressions` content around page 2.
- Out-of-book query scores below the threshold.
- Retrieval results include page and section metadata.
- Tests pass inside Docker.

## Out of Scope for This Phase

- LLM answer generation.
- Safety refusal text.
- Kubernetes manifests.
