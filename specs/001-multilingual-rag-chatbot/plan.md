# Implementation Plan: Multilingual RAG Chatbot

**Branch**: `001-multilingual-rag-chatbot` | **Date**: 2026-03-27 | **Spec**: [specs/001-multilingual-rag-chatbot/spec.md](spec.md)  
**Input**: Feature specification from `/specs/001-multilingual-rag-chatbot/spec.md`

## Summary

A cross-lingual retrieval-augmented generation chatbot that allows users to ask
questions in any human language and receive accurate answers grounded in
documents that may be written in entirely different languages. The system
achieves this with zero translation calls at any stage by exploiting a shared
multilingual semantic embedding space (`intfloat/multilingual-e5-large-instruct`),
multilingual reranking (`cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`), and a
multilingual LLM (`llama-3.3-70b-versatile` via Groq) that natively understands
mixed-language context and responds in the query language.

## Technical Context

**Language/Version**: Python 3.11+  
**Primary Dependencies**: FastAPI 0.115+, sentence-transformers 3.3+, ChromaDB 0.6+, LangChain 0.3+, langdetect 1.0.9, Groq SDK 0.12+, Streamlit 1.40+, pytest 8.3+  
**Storage**: ChromaDB persistent local vector store (`./chroma_db`); no relational DB  
**Testing**: pytest with httpx for contract tests; pytest for unit and cross-lingual integration tests  
**Target Platform**: Linux server (Docker Compose); macOS for local development  
**Project Type**: Web service (FastAPI backend) + Web application (Streamlit frontend)  
**Performance Goals**: End-to-end chat response < 10 seconds for corpus ≤ 1,000 chunks on CPU  
**Constraints**: Zero translation calls (hard constraint); all ML models run locally on CPU; Groq free tier for LLM; no paid APIs  
**Scale/Scope**: Single-user / small-team evaluation deployment; corpus up to 10,000 chunks for v1

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Check | Status |
|---|---|---|
| I. No-Translation Pipeline | No translation API/library/model anywhere in ingestion, retrieval, reranking, or generation | ✅ PASS — all cross-lingual work done via multilingual models |
| II. Contract-First API Design | `specs/openapi.yaml` must exist before any route implementation | ✅ PASS — OpenAPI contract is Phase 1 deliverable, precedes implementation |
| III. Test-First Development | Failing tests committed before implementation PRs | ✅ PASS — tasks.md will mandate test tasks before implementation tasks |
| IV. Multilingual Model Selection | Embedding = `multilingual-e5-large-instruct`; Reranker = `mmarco-mMiniLMv2`; LLM = `llama-3.3-70b-versatile` via Groq | ✅ PASS — all three locked in stack below |
| V. Observability & Latency | `latency_ms`, `rerank_score`, `detected_query_language` on all chat responses | ✅ PASS — encoded in FR-014 and OpenAPI contract |
| VI. Single Shared Index | One ChromaDB collection; no language partitioning; no BM25 primary retriever | ✅ PASS — single `multilingual_docs` collection, cosine similarity only |
| VII. Language-Aware Chunking | CJK 300/50, RTL 400/60, Latin 512/80; no translation in chunker | ✅ PASS — chunker uses `langdetect` for strategy selection only |

**Gate result: ALL PASS — Phase 0 research may proceed.**

## Project Structure

### Documentation (this feature)

```text
specs/001-multilingual-rag-chatbot/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   └── openapi.yaml     # Phase 1 output — API contract
└── tasks.md             # Phase 2 output (/speckit.tasks — NOT created by /speckit.plan)
```

### Source Code (repository root)

```text
src/
├── api/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app, router registration, /health
│   ├── models.py                # Pydantic models derived from openapi.yaml
│   └── routes/
│       ├── __init__.py
│       ├── chat.py              # POST /chat
│       └── ingest.py            # POST /ingest
├── core/
│   ├── __init__.py
│   ├── embedder.py              # MultilingualEmbedder (singleton, e5-large-instruct)
│   ├── retriever.py             # MultilingualRetriever (ChromaDB cosine search)
│   ├── reranker.py              # MultilingualReranker (mmarco cross-encoder)
│   └── generator.py             # MultilingualGenerator (Groq llama-3.3-70b)
└── ingestion/
    ├── __init__.py
    ├── chunker.py               # Language-aware chunker (CJK / RTL / Latin)
    └── pipeline.py              # IngestionPipeline (orchestrates chunker + embedder + ChromaDB)

frontend/
└── app.py                       # Streamlit chat UI

specs/
└── openapi.yaml                 # Authoritative API contract (source of truth)

tests/
├── contract/
│   └── test_openapi_compliance.py   # Validates FastAPI routes match openapi.yaml
├── integration/
│   ├── test_cross_lingual_retrieval.py  # French query → English docs, etc.
│   └── test_ingestion_pipeline.py       # Multi-language ingest + query round-trip
└── unit/
    ├── test_chunker.py          # CJK / RTL / Latin chunking strategies
    ├── test_embedder.py         # Embed query/passage, prefix correctness
    ├── test_retriever.py        # ChromaDB search, cosine similarity
    └── test_reranker.py         # Cross-encoder scoring

Dockerfile
Dockerfile.frontend
docker-compose.yml
requirements.txt
.github/
└── workflows/
    └── ci.yml                   # GitHub Actions: test + lint + spec compliance
```

**Structure Decision**: Web application layout (FastAPI backend + Streamlit
frontend as separate services) with a shared `src/` library. The backend
exposes the RAG pipeline via REST; the frontend consumes it. Tests are separated
into contract, integration, and unit tiers per constitution Principle III.

## Complexity Tracking

> No constitution violations — complexity tracking not required.
