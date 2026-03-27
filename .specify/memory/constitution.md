<!--
SYNC IMPACT REPORT
==================
Version change:       1.0.0 → 1.1.0 (MINOR — new principles added)
Bump rationale:       Added Principles VI and VII to encode two key architectural
                      decisions from the design session that were implicit but
                      uncodified: single shared vector index and language-aware
                      chunking strategy.

Modified principles:  None
Added sections:       Principle VI (Single Shared Index),
                      Principle VII (Language-Aware Chunking)
Removed sections:     None

Templates checked:
  ✅ .specify/templates/plan-template.md      — Constitution Check gate spans I–VII; no structural change needed
  ✅ .specify/templates/spec-template.md      — FR pattern aligns with all principles
  ✅ .specify/templates/tasks-template.md     — Phase structure unchanged; VI/VII add new task criteria
  ✅ .specify/templates/checklist-template.md — No principle references; no change needed
  ✅ .specify/templates/agent-file-template.md — No principle references; no change needed

Deferred TODOs:       None.
-->

# Multilingual RAG Chatbot Constitution

## Core Principles

### I. No-Translation Pipeline (NON-NEGOTIABLE)

The system MUST never call any translation API, library, or model at any stage
of the pipeline — including ingestion, embedding, retrieval, reranking, and
generation. All cross-lingual understanding MUST be achieved exclusively through
multilingual models that operate in a shared semantic space.

- Translation calls in any form are a hard build-failure condition.
- Language detection (`langdetect`) is permitted ONLY for chunking strategy
  selection and metadata tagging — never for routing or translation.
- The LLM MUST be instructed via system prompt to respond in the user's query
  language, not by detecting and translating output.

**Rationale**: Translation introduces latency, error compounding, and a
dependency on external services. The multilingual embedding space makes
translation structurally unnecessary at retrieval time; a capable multilingual
LLM makes it unnecessary at generation time.

### II. Contract-First API Design

All API endpoints MUST be defined in `specs/openapi.yaml` before any
implementation begins. Pydantic models MUST be derived from the OpenAPI schema
— never authored independently first.

- A GitHub Issue with an OpenAPI diff MUST be opened before any route changes.
- The `/docs` endpoint served by FastAPI MUST at all times reflect the current
  `specs/openapi.yaml` contract.
- Response schemas MUST include `latency_ms` and `detected_query_language` on
  all chat responses; this is non-negotiable for observability.

**Rationale**: The OpenAPI spec is the single source of truth. It enables
frontend, tests, and implementation to be developed in parallel and prevents
schema drift.

### III. Test-First Development (NON-NEGOTIABLE)

TDD MUST be followed on every feature: tests are written and reviewed before
implementation code is written. The Red-Green-Refactor cycle is strictly
enforced.

- No implementation PR may be opened without a corresponding failing test
  committed first.
- Contract tests (validating OpenAPI schema compliance) MUST exist for every
  route.
- Integration tests MUST cover at least one cross-lingual scenario per pipeline
  component (e.g., French query → English document → correct retrieval).
- CI MUST block merge on any failing test.

**Rationale**: Cross-lingual correctness is subtle and easy to break silently.
Tests that assert behavior across language pairs are the only reliable safety
net.

### IV. Multilingual Model Selection

Every model in the pipeline MUST natively support multilingual input without
language-specific fine-tuning or preprocessing.

- **Embedding**: `intfloat/multilingual-e5-large-instruct` (open-source,
  self-hosted). Passages MUST be prefixed with `"passage: "` and queries with
  `"query: "` as required by the model's instruction format.
- **Reranker**: `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` (open-source,
  self-hosted). This model is trained on multilingual MS-MARCO and handles
  cross-lingual query-passage pairs natively.
- **LLM**: `llama-3.3-70b-versatile` via Groq API (free tier). Any replacement
  MUST be validated against a multilingual benchmark before adoption.
- **Vector DB**: ChromaDB with cosine similarity. Collection name:
  `multilingual_docs`.
- Substituting any of the above MUST go through a constitution amendment.

**Rationale**: Model choice is an architectural decision, not an implementation
detail. Locking models in the constitution prevents ad-hoc substitution that
silently degrades cross-lingual performance.

### V. Observability & Latency Accountability

Every chat API response MUST report `latency_ms` for the full pipeline. Every
ingestion operation MUST report `chunks_indexed` and `languages_detected`.

- Structured logging MUST be enabled in all pipeline stages (embedding,
  retrieval, reranking, generation) with millisecond-level timing.
- Reranking MUST expose `rerank_score` per source chunk in API responses so
  retrieval quality is auditable.
- No silent failures: pipeline errors MUST surface as structured HTTP error
  responses, never as empty or hallucinated answers.

**Rationale**: Latency is a first-class concern because this system explicitly
avoids translation to keep latency low. Without measurement, the promise cannot
be verified.

### VI. Single Shared Index (NON-NEGOTIABLE)

All documents in all languages MUST be indexed into a single shared vector
collection. Language-partitioned indexes and detect-and-route patterns are
forbidden.

- A single ChromaDB collection (`multilingual_docs`) holds all chunks regardless
  of source language.
- Routing a query to a language-specific sub-index is a design violation — the
  multilingual embedding model's shared semantic space makes it unnecessary.
- BM25 or keyword search MUST NOT be used as the primary retriever; it is
  language-specific by nature and will miss cross-lingual matches. If hybrid
  search is added in future, BM25 MUST only be a secondary signal and MUST go
  through a constitution amendment.
- Language metadata (`language` field) stored per chunk is for observability and
  source attribution only — never for routing or filtering during retrieval.

**Rationale**: Separate indexes per language fragment the semantic space,
prevent cross-lingual retrieval (e.g., a French query finding a relevant English
document), and multiply maintenance burden. The shared multilingual embedding
space is the entire source of cross-lingual power — partitioning it away
nullifies the architecture.

### VII. Language-Aware Chunking Without Translation

Document chunking MUST adapt its strategy to the detected script family of the
source text. This is the only permissible use of language detection during
ingestion (see Principle I).

- **CJK** (Chinese, Japanese, Korean — `zh-cn`, `zh-tw`, `ja`, `ko`): chunk
  size 300 tokens, overlap 50, CJK sentence-end separators (`。！？`) first.
- **RTL** (Arabic, Hebrew, Farsi, Urdu — `ar`, `he`, `fa`, `ur`): chunk
  size 400 tokens, overlap 60, standard punctuation separators.
- **Latin-alphabet and other scripts**: chunk size 512 tokens, overlap 80,
  paragraph → sentence → word separator cascade.
- Chunking strategy changes MUST be validated with multilingual retrieval tests
  before merging; a change that improves one language family MUST NOT degrade
  another.
- Empty or whitespace-only chunks MUST be discarded before embedding.

**Rationale**: CJK text is semantically denser per character than Latin text;
applying Latin chunk sizes to CJK inflates chunk count and degrades retrieval
precision. RTL scripts require standard punctuation-based splitting. Adapting
chunk boundaries to script family improves retrieval quality without any
translation.

## Technology Stack & Constraints

**Language**: Python 3.11+
**Backend**: FastAPI 0.115+ with Uvicorn
**Frontend**: Streamlit 1.40+
**Embedding model**: `intfloat/multilingual-e5-large-instruct` (sentence-transformers)
**Reranker model**: `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` (sentence-transformers)
**Vector store**: ChromaDB (persistent, local; path: `./chroma_db`)
**LLM provider**: Groq API — model `llama-3.3-70b-versatile`
**Chunker**: LangChain `RecursiveCharacterTextSplitter` with language-aware separators
**Language detection**: `langdetect` (chunking/metadata only — see Principle I)
**Infra**: Docker Compose for local development
**CI/CD**: GitHub Actions (free tier)

**Free-tier constraint**: No paid external APIs may be introduced without a
constitution amendment. Groq free tier is the approved LLM provider. All
embedding and reranking MUST run locally.

**OWASP compliance**: API inputs MUST be validated via Pydantic before
processing. File uploads MUST be sanitized (UTF-8 decode with error ignore,
size-bounded). No raw SQL; ChromaDB client handles persistence safely.

## Spec-Driven Development Workflow

All feature work MUST follow this sequence without exception:

1. **GitHub Issue** — Open a feature spec issue using the `.github/ISSUE_TEMPLATE/feature.md`
   template. Include acceptance criteria and any OpenAPI diff.
2. **Update `specs/openapi.yaml`** — The API contract is amended first. This
   is the gate that unblocks all parallel work.
3. **Update `src/api/models.py`** — Pydantic models are updated to mirror the
   revised OpenAPI schemas.
4. **Write failing tests** — Contract tests and at least one cross-lingual
   integration test MUST be committed and confirmed failing in CI.
5. **Implement** — Write production code to make the tests pass.
6. **PR → CI gate → merge** — CI MUST pass spec-compliance validation, all
   tests, and linting before merge to `main`.

Branch naming: `###-short-description` (e.g., `001-multilingual-ingestion`).
No direct commits to `main`.

## Governance

This constitution supersedes all other development practices in this repository.
Any deviation requires a formal amendment:

- **PATCH** amendments (wording, clarifications): single-author PR + approval.
- **MINOR** amendments (new principle or section): PR with written rationale +
  one reviewer approval + tasks-template.md / spec-template.md consistency check.
- **MAJOR** amendments (principle removal or redefinition): PR with written
  rationale, migration plan, and two reviewer approvals.

`CONSTITUTION_VERSION` MUST be incremented per semantic versioning rules and
the `LAST_AMENDED_DATE` updated on every merge that modifies this file.

All PRs and code reviews MUST verify compliance with Principles I–VII before
approval. The Constitution Check section in `plan-template.md` is the
enforcement gate for each feature plan.

**Version**: 1.1.0 | **Ratified**: 2026-03-27 | **Last Amended**: 2026-03-27
