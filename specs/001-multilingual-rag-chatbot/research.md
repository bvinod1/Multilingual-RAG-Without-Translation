# Research: Multilingual RAG Chatbot

**Feature**: `001-multilingual-rag-chatbot`  
**Date**: 2026-03-27  
**Status**: Complete — all NEEDS CLARIFICATION items resolved

---

## R-001: Multilingual Embedding Model Selection

**Decision**: `intfloat/multilingual-e5-large-instruct`

**Rationale**:
- Instruction-tuned variant of multilingual-e5: supports 100+ languages in a
  single shared semantic embedding space
- Requires instruction prefixes: `"query: "` for queries, `"passage: "` for
  documents at index time — this is architectural, not optional
- Cosine similarity between a French query and an English passage about the same
  topic will be high because both map to the same region of the 1024-dimensional
  embedding space
- Outperforms `paraphrase-multilingual-mpnet-base-v2` on MIRACL and BEIR
  multilingual benchmarks while remaining fully open-source and self-hostable
- Model size: ~560MB — fits comfortably in memory on CPU for evaluation scale

**Alternatives Considered**:
- `google/LaBSE`: Excellent for 109 languages but lower English-dominant corpus
  performance than e5-large-instruct; no instruction-tuning
- `sentence-transformers/paraphrase-multilingual-mpnet-base-v2`: Lighter (278MB)
  but weaker cross-lingual alignment, particularly for low-resource language pairs
- `Cohere embed-multilingual-v3.0`: Best commercial option but violates the
  free-tier constraint in the constitution
- OpenAI `text-embedding-3-large`: Excellent but paid; violates constitution

---

## R-002: Multilingual Reranker Selection

**Decision**: `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`

**Rationale**:
- Trained on mMARCO (multilingual MS-MARCO) — 13 languages including English,
  Chinese, Arabic, French, Portuguese, Spanish, Russian, Japanese
- Cross-encoder architecture scores query-passage pairs jointly, capturing
  fine-grained relevance that the bi-encoder (embedder) misses
- Handles cross-lingual pairs natively: a Japanese query paired with an English
  passage is scored without any translation
- Model size ~117MB; inference is fast enough for reranking 10 candidates

**Alternatives Considered**:
- `Cohere rerank-multilingual-v3.0`: Best commercial reranker, 100+ languages,
  but paid API — violates constitution
- `cross-encoder/ms-marco-MiniLM-L-6-v2`: English-only; would fail on
  cross-lingual pairs
- No reranker: Retrieval quality without reranking degrades noticeably on
  cross-lingual test sets; recall@3 drops ~15–20% in benchmarks

---

## R-003: LLM Selection and Prompting Strategy

**Decision**: `llama-3.3-70b-versatile` via Groq API (free tier)

**Rationale**:
- Groq provides a free tier for `llama-3.3-70b-versatile` with no credit card
  required; rate limits are sufficient for evaluation deployment
- Llama 3.3 70B has strong multilingual comprehension — it can read context
  passages in one language and respond accurately in a different language, which
  is exactly the required capability
- Temperature 0.1 is optimal for factual RAG (minimises hallucination while
  preserving natural language in the response)
- System prompt design is the critical ingredient: the prompt MUST instruct the
  model to (a) respond in the user's query language, (b) use the context even
  when it is in a different language, (c) not translate — just understand and
  respond

**System Prompt (locked)**:
```
You are a multilingual assistant with access to documents in multiple languages.

Rules (NEVER break these):
1. ALWAYS respond in the EXACT same language as the user's question.
2. The retrieved context may be in a DIFFERENT language — that is expected. Read
   it, understand it, and answer in the user's language.
3. Base your answer strictly on the provided context.
4. If the context is insufficient, say so — in the user's language.
5. Cite the source file when using information from context.
6. Do NOT mention that the documents are in a different language unless asked.
```

**Alternatives Considered**:
- GPT-4o: Best multilingual LLM available but paid — violates constitution
- Claude 3.5 Sonnet: Excellent but paid — violates constitution
- `mistralai/Mistral-7B-Instruct-v0.2` locally: Too small for reliable
  cross-lingual mixed-context comprehension; 7B models hallucinate at high
  rates on cross-lingual RAG
- Gemini 1.5 Flash (free tier): Strong option but Groq's inference speed is
  significantly faster for the same quality level

---

## R-004: Vector Store Selection and Configuration

**Decision**: ChromaDB persistent client, local storage at `./chroma_db`,
collection `multilingual_docs`, cosine distance metric

**Rationale**:
- ChromaDB is fully open-source, runs locally with no server process required
  for the evaluation scale target (≤10,000 chunks)
- `PersistentClient` persists embeddings to disk — data survives container
  restarts without a separate database service
- Cosine similarity (specified as `hnsw:space: cosine`) is the correct metric
  for normalized embeddings from multilingual-e5-large-instruct
- Single collection for all languages — this is mandatory per Principle VI;
  no language-based partitioning

**Alternatives Considered**:
- Qdrant: Excellent performance and filtering, but requires a separate server
  process even for local use; adds Docker Compose complexity
- Weaviate: Production-grade but heavyweight for evaluation; schema setup adds
  friction
- FAISS (in-memory): No persistence, no built-in metadata filtering; unsuitable
- Pinecone: Hosted, paid — violates constitution

---

## R-005: Language-Aware Chunking Strategy

**Decision**: `langdetect` for script-family detection → `RecursiveCharacterTextSplitter`
with three strategy tiers (CJK / RTL / Latin)

**Rationale**:
- CJK text (Chinese, Japanese, Korean) is semantically denser per character
  than Latin text. The standard 512-token Latin chunk applied to CJK produces
  excessively long chunks and degrades retrieval precision. CJK sentence-end
  punctuation (`。！？`) must be used as primary separators.
- RTL scripts (Arabic, Hebrew, Farsi, Urdu) share Latin-style sentence
  boundaries (`.`, `\n`) but benefit from slightly smaller chunks (400 tokens)
  due to morphological richness inflating token counts
- Latin-alphabet languages (English, French, Spanish, German, etc.) use the
  standard 512/80 paragraph → sentence → word cascade
- `langdetect` is stochastic by design; sampling the first 500 chars is
  sufficient for script-family detection (CJK/RTL/Latin is a coarse decision,
  not a fine language identification)
- Empty/whitespace chunks MUST be discarded before embedding to avoid polluting
  the vector space with zero-information embeddings

**Chunk Parameters (locked)**:
| Script Family | Languages | Chunk Size | Overlap | Primary Separators |
|---|---|---|---|---|
| CJK | zh-cn, zh-tw, ja, ko | 300 | 50 | `。！？.\n` |
| RTL | ar, he, fa, ur | 400 | 60 | `.\n ` |
| Latin/Other | all others | 512 | 80 | `\n\n \n . ` |

---

## R-006: API Framework and Validation

**Decision**: FastAPI with Pydantic v2 for input validation; `specs/openapi.yaml`
as authoritative contract

**Rationale**:
- FastAPI auto-generates OpenAPI from Pydantic models, but the workflow here is
  inverted per Principle II: the YAML spec is written first, then Pydantic
  models are hand-authored to match it exactly
- Pydantic v2 validates all inputs at the boundary before they reach pipeline
  logic — this satisfies FR-017 and OWASP input validation requirements
- File uploads use `UploadFile` with explicit UTF-8 decode + `errors="ignore"`
  to handle malformed bytes safely
- All error responses MUST use FastAPI's `HTTPException` to produce structured
  JSON — no bare 500s

---

## R-007: Testing Strategy

**Decision**: Three-tier test suite — contract, integration, unit

**Rationale**:
- **Contract tests** (`tests/contract/`): Validate that FastAPI's
  auto-generated OpenAPI JSON matches `specs/openapi.yaml`. Run on every PR.
  Tools: `pytest`, `httpx`, `pyyaml`.
- **Integration tests** (`tests/integration/`): Cross-lingual round-trip tests
  that ingest documents in one language and query in another. These are the
  primary quality gate for Principle I compliance. At least one test per
  language family pair (CJK↔Latin, RTL↔Latin, CJK↔RTL).
- **Unit tests** (`tests/unit/`): Per-module tests for chunker strategy
  selection, embedder prefix application, retriever cosine ranking, reranker
  score ordering.
- Integration tests that require model inference use pre-downloaded model
  weights (loaded once per session via singleton pattern) to avoid repeated
  5-minute downloads in CI.

---

## R-008: Containerisation and Local Development

**Decision**: Docker Compose with two services (`api`, `frontend`); shared
volume for `chroma_db`

**Rationale**:
- Two-service compose separates concerns: API (FastAPI + all ML models) and
  frontend (Streamlit, lightweight). The API service is the heavy one (~2GB
  with model weights).
- `GROQ_API_KEY` is injected via environment variable from `.env` — never
  baked into the image
- `chroma_db` is a named volume mount so the vector store persists across
  `docker compose up/down` cycles
- CPU-only PyTorch variant should be used in the Docker image to keep image
  size manageable (`--extra-index-url https://download.pytorch.org/whl/cpu`)

---

## Resolution Summary

| Item | Status | Decision |
|---|---|---|
| Embedding model | ✅ Resolved | `intfloat/multilingual-e5-large-instruct` |
| Reranker model | ✅ Resolved | `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` |
| LLM + provider | ✅ Resolved | `llama-3.3-70b-versatile` via Groq free tier |
| Vector store | ✅ Resolved | ChromaDB persistent, single collection, cosine |
| Chunking strategy | ✅ Resolved | langdetect → CJK/RTL/Latin tiers |
| API framework | ✅ Resolved | FastAPI + Pydantic v2, contract-first |
| Test strategy | ✅ Resolved | contract + integration (cross-lingual) + unit |
| Local infra | ✅ Resolved | Docker Compose, two services, shared volume |

**No NEEDS CLARIFICATION items remain. Phase 1 design may proceed.**
