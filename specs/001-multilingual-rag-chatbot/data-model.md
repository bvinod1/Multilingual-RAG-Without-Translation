# Data Model: Multilingual RAG Chatbot

**Feature**: `001-multilingual-rag-chatbot`  
**Date**: 2026-03-27  
**Source**: spec.md Key Entities + research.md decisions

---

## Entities

### Document

A user-supplied file submitted via the `/ingest` endpoint for indexing.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `filename` | `str` | non-empty, max 255 chars | Originating upload filename |
| `raw_content` | `str` | non-empty after decode | UTF-8 decoded, errors ignored |
| `detected_language` | `str` | ISO 639 code or `"unknown"` | Derived from first 500 chars via `langdetect` |
| `script_family` | `enum` | `CJK \| RTL \| LATIN` | Derived from `detected_language`; controls chunking strategy |

**Validation rules**:
- `raw_content` after whitespace strip must not be empty — discard Document if empty
- `detected_language` is best-effort; falls back to `"unknown"` on `LangDetectException`
- `script_family` is derived deterministically from `detected_language` using a static mapping

**State transitions**: Document → (chunked) → N × Chunk objects

---

### Chunk

A semantically bounded segment produced by the language-aware chunker from a Document.
Stored as a record in ChromaDB.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `str` | UUID4, globally unique | ChromaDB document ID |
| `content` | `str` | non-empty, non-whitespace-only | The text segment |
| `source_file` | `str` | non-empty | `Document.filename` |
| `language` | `str` | ISO 639 code or `"unknown"` | Inherited from parent Document |
| `embedding` | `list[float]` | length 1024, L2-normalised | Produced by `multilingual-e5-large-instruct` with `"passage: "` prefix |

**Validation rules**:
- Chunks where `content.strip() == ""` MUST be discarded before embedding
- `embedding` vector is always L2-normalised (cosine distance = 1 − dot product)
- ChromaDB metadata payload stores `source_file` and `language`; `content` stored in `documents` field

**Persistence**: ChromaDB collection `multilingual_docs`, persistent at `./chroma_db`

---

### Query

A natural language question submitted by a user via the `/chat` endpoint.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| `query` | `str` | non-empty, max 2000 chars | Raw user question in any language |
| `top_k` | `int` | 1–20, default 5 | Number of final source chunks to return |
| `session_id` | `str \| None` | max 64 chars, nullable | Optional client-side session identifier for history tracking |

**Validation rules**:
- `query.strip()` must not be empty — return HTTP 422 if empty
- `top_k` validated by Pydantic with `ge=1, le=20`
- `session_id` is metadata only — not used server-side in v1

---

### RetrievedChunk

A Chunk candidate returned from the vector store for a given Query, augmented
with retrieval and reranking scores.

| Field | Type | Notes |
|---|---|---|
| `content` | `str` | The chunk text |
| `source_file` | `str` | Originating document filename |
| `language` | `str` | Detected language of the chunk |
| `cosine_score` | `float` | 1 − ChromaDB cosine distance; range [−1, 1] |
| `rerank_score` | `float` | Cross-encoder logit score; higher = more relevant |

**State transitions**:
- Raw retrieval: top-10 candidates with `cosine_score`
- After reranking: sorted by `rerank_score` descending, top-`top_k` retained
- Returned to caller: top-`top_k` with both scores; `rerank_score` is the
  `relevance_score` in API responses

---

### ChatResponse

The final output of the RAG pipeline for a single Query.

| Field | Type | Notes |
|---|---|---|
| `answer` | `str` | LLM-generated answer in the query's language |
| `sources` | `list[Source]` | Top-`top_k` RetrievedChunks used as context |
| `detected_query_language` | `str` | ISO 639 code detected from the query text |
| `latency_ms` | `float` | Wall-clock time for the full pipeline in milliseconds |

---

### IngestResponse

The output of the ingestion pipeline for a batch of uploaded files.

| Field | Type | Notes |
|---|---|---|
| `chunks_indexed` | `int` | Total chunks successfully embedded and stored |
| `languages_detected` | `list[str]` | Deduplicated ISO 639 language codes from all chunks |

---

## Relationships

```
User uploads 1..N Documents
    │
    ▼
Each Document produces 1..M Chunks (language-aware chunking)
    │
    ▼
Each Chunk has 1 Embedding vector → stored in ChromaDB
    │
    ▼
A Query produces a vector → ChromaDB returns K RetrievedChunks (cosine)
    │
    ▼
Reranker re-scores K RetrievedChunks → top-N selected
    │
    ▼
LLM receives top-N chunk contents as context → produces ChatResponse
```

---

## ChromaDB Schema

**Collection name**: `multilingual_docs`  
**Distance metric**: `cosine` (via `hnsw:space`)  
**Vector dimension**: 1024 (fixed by `multilingual-e5-large-instruct`)

```
Collection: multilingual_docs
├── documents[]   → Chunk.content (str)
├── embeddings[]  → Chunk.embedding (list[float], dim=1024)
├── ids[]         → Chunk.id (UUID4 str)
└── metadatas[]   → { "source_file": str, "language": str }
```

---

## Validation Summary

| Entity | Key Constraint | Enforcement |
|---|---|---|
| Document | Non-empty content after decode | `pipeline.py` pre-check |
| Chunk | Non-whitespace content before embed | `chunker.py` filter |
| Query | Non-empty, max 2000 chars | Pydantic `ChatRequest` |
| Query | `top_k` in [1, 20] | Pydantic `ge=1, le=20` |
| File upload | UTF-8 decode, size bounded | FastAPI `UploadFile` + `errors="ignore"` |
| API response | Structured errors on all failures | FastAPI `HTTPException` |
