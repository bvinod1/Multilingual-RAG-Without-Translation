---
description: "Task list for 001-multilingual-rag-chatbot implementation"
---

# Tasks: Multilingual RAG Chatbot

**Input**: Design documents from `/specs/001-multilingual-rag-chatbot/`
**Prerequisites**: plan.md ✅, spec.md ✅, research.md ✅, data-model.md ✅, contracts/openapi.yaml ✅, quickstart.md ✅

**Tests**: Included — required by Constitution Principle III (TDD NON-NEGOTIABLE). Tests are written before implementation in each phase.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Which user story ([US1]–[US4]) — setup/foundational/polish phases have no story label
- Exact file paths included in all descriptions

## Path Conventions

- Backend source: `src/` at repository root
- Frontend: `frontend/`
- Tests: `tests/contract/`, `tests/integration/`, `tests/unit/`
- API contract (authoritative): `specs/openapi.yaml`
- Docker: `Dockerfile`, `Dockerfile.frontend`, `docker-compose.yml` at root

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Create project scaffold, environment config, Docker, and CI. No functional code yet.

- [X] T001 Create full directory structure: `src/api/routes/`, `src/core/`, `src/ingestion/`, `frontend/`, `tests/contract/`, `tests/integration/`, `tests/unit/`, `specs/`
- [X] T002 Create `requirements.txt` with pinned versions: fastapi==0.115.0, uvicorn[standard]==0.30.0, sentence-transformers==3.3.0, chromadb==0.6.0, langchain==0.3.0, langchain-text-splitters==0.3.0, langdetect==1.0.9, groq==0.12.0, streamlit==1.40.0, python-multipart==0.0.12, pypdf==4.3.0, pytest==8.3.0, httpx==0.27.0, pyyaml==6.0.2, ruff==0.6.0
- [X] T003 [P] Create `.env.example` with `GROQ_API_KEY=gsk_your_key_here` and `CHROMA_DB_PATH=./chroma_db`
- [X] T004 [P] Create `Dockerfile` with Python 3.11-slim base, CPU-only PyTorch (`--extra-index-url https://download.pytorch.org/whl/cpu`), `requirements.txt` install, `uvicorn src.api.main:app` entrypoint
- [X] T005 [P] Create `Dockerfile.frontend` with Python 3.11-slim base, streamlit install, `streamlit run frontend/app.py` entrypoint
- [X] T006 Create `docker-compose.yml` with `api` service (port 8000, `GROQ_API_KEY` env, `./chroma_db` volume mount) and `frontend` service (port 8501, `API_URL` env, depends_on api)

**Checkpoint**: Project scaffold ready — implementation can begin.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: API contract, Pydantic models, FastAPI skeleton, and CI workflow. MUST be complete before any user story implementation begins.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T007 Copy `specs/001-multilingual-rag-chatbot/contracts/openapi.yaml` to `specs/openapi.yaml` — this is the authoritative repo-root contract that FastAPI /docs must always reflect
- [X] T008 Create `src/api/models.py` with Pydantic v2 models mirroring `specs/openapi.yaml` schemas: `ChatRequest` (query: str min=1 max=2000, top_k: int ge=1 le=20 default=5, session_id: str|None), `Source` (content, source_file, language, relevance_score: float), `ChatResponse` (answer, sources: list[Source], detected_query_language, latency_ms: float), `IngestResponse` (chunks_indexed: int, languages_detected: list[str]), `HealthResponse` (status: Literal["ok"])
- [X] T009 Create `src/api/main.py` with FastAPI app instance, `GET /health` returning `HealthResponse(status="ok")`, router include stubs (chat and ingest routers registered but routes not yet implemented), `openapi_url="/openapi.json"`, `docs_url="/docs"`
- [X] T010 [P] Create all `__init__.py` files: `src/__init__.py`, `src/api/__init__.py`, `src/api/routes/__init__.py`, `src/core/__init__.py`, `src/ingestion/__init__.py`
- [X] T011 [P] Create `.github/workflows/ci.yml`: Python 3.11 setup, `pip install -r requirements.txt`, `pytest tests/ -v --ignore=tests/integration/`, `ruff check src/`, triggered on push to main and PRs

**Checkpoint**: Foundation complete — all user stories can now begin independently.

---

## Phase 3: User Story 1 — Cross-Lingual Question Answering (Priority: P1) 🎯 MVP

**Goal**: A user asks a question in any language and receives an accurate answer in that language, even when source documents are in a different language. Zero translation at any stage.

**Independent Test**: Run `pytest tests/integration/test_cross_lingual_retrieval.py -v` — seeds an English-only index, submits a French query via `POST /chat`, asserts response language is French and answer is grounded in English source content.

### Tests for User Story 1 ⚠️ Write FIRST — must FAIL before implementation

- [X] T012 [P] [US1] Write failing contract test for `POST /chat` schema compliance (request shape, required response fields: `answer`, `sources`, `detected_query_language`, `latency_ms`) in `tests/contract/test_openapi_compliance.py`
- [X] T013 [P] [US1] Write failing cross-lingual integration test: ingest English text → query in French → assert response is in French, `sources[0].language == "en"`, `latency_ms > 0` in `tests/integration/test_cross_lingual_retrieval.py`
- [X] T014 [P] [US1] Write failing unit tests for `MultilingualEmbedder`: `embed_query` applies `"query: "` prefix, `embed_passage` applies `"passage: "` prefix, output vector length == 1024, vectors are L2-normalised in `tests/unit/test_embedder.py`
- [X] T015 [P] [US1] Write failing unit tests for `MultilingualRetriever`: returns top-k results ordered by cosine score, no language filter applied, `score` field present on each result in `tests/unit/test_retriever.py`
- [X] T016 [P] [US1] Write failing unit tests for `MultilingualReranker`: results sorted by `rerank_score` descending, cross-lingual pair (EN passage, FR query) receives non-zero score in `tests/unit/test_reranker.py`

### Implementation for User Story 1

- [X] T017 [P] [US1] Implement `MultilingualEmbedder` singleton in `src/core/embedder.py`: loads `intfloat/multilingual-e5-large-instruct`, `embed_query(text)` prefixes `"query: "`, `embed_passage(text)` prefixes `"passage: "`, `embed_passages_batch(texts)` for batch indexing, `normalize_embeddings=True`, device `"cpu"`
- [X] T018 [P] [US1] Implement `MultilingualReranker` singleton in `src/core/reranker.py`: loads `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`, `rerank(query, candidates, top_n)` scores (query, content) pairs, sorts by score descending, returns top_n with `rerank_score` field added
- [X] T019 [US1] Implement `MultilingualRetriever` in `src/core/retriever.py`: connects to `PersistentClient(path=chroma_db_path)`, `get_or_create_collection("multilingual_docs", metadata={"hnsw:space": "cosine"})`, `retrieve(query, top_k)` calls `MultilingualEmbedder.get().embed_query()`, queries ChromaDB, returns list with `content`, `source_file`, `language`, `score` fields (depends on T017)
- [X] T020 [US1] Implement `MultilingualGenerator` in `src/core/generator.py`: Groq client from `GROQ_API_KEY` env var, model `llama-3.3-70b-versatile`, temperature 0.1, `generate(query, context_chunks)` builds context string with `[Source: file | Language: lang]` headers, applies locked system prompt from research.md R-003
- [X] T021 [US1] Implement `POST /chat` route in `src/api/routes/chat.py`: `time.time()` for latency, `MultilingualEmbedder` → `MultilingualRetriever.retrieve(top_k=top_k*2)` → `MultilingualReranker.rerank(top_n=top_k)` → `MultilingualGenerator.generate()`, `langdetect.detect()` for `detected_query_language`, returns `ChatResponse` (depends on T019, T020)
- [X] T022 [US1] Register chat router in `src/api/routes/__init__.py` and include in `src/api/main.py`; confirm `GET /docs` shows `/chat` endpoint matching `specs/openapi.yaml`

**Checkpoint**: US1 fully functional — `pytest tests/integration/test_cross_lingual_retrieval.py` passes. MVP demonstrable.

---

## Phase 4: User Story 2 — Multilingual Document Ingestion (Priority: P2)

**Goal**: An administrator uploads documents in any language combination. System detects script family, applies language-appropriate chunking (no translation), embeds chunks, and stores in the single shared vector collection.

**Independent Test**: Run `pytest tests/integration/test_ingestion_pipeline.py -v` — uploads English, French, and Japanese files, asserts `chunks_indexed > 0`, `languages_detected` contains all three language codes, then queries and gets correct results per language.

### Tests for User Story 2 ⚠️ Write FIRST — must FAIL before implementation

- [X] T023 [P] [US2] Write failing contract test for `POST /ingest` schema compliance (multipart/form-data request, `chunks_indexed: int`, `languages_detected: list[str]` response) in `tests/contract/test_openapi_compliance.py`
- [X] T024 [P] [US2] Write failing integration test: upload 3 files (EN, FR, JA), assert `chunks_indexed >= 3`, `"en" in languages_detected`, `"fr" in languages_detected`, `"ja" in languages_detected` in `tests/integration/test_ingestion_pipeline.py`
- [X] T025 [P] [US2] Write failing unit tests for chunker: CJK text uses `。` separator and chunk_size=300, RTL text uses chunk_size=400, Latin text uses chunk_size=512, empty chunks are discarded, `langdetect` failure falls back to Latin strategy in `tests/unit/test_chunker.py`

### Implementation for User Story 2

- [X] T026 [US2] Implement language-aware chunker in `src/ingestion/chunker.py`: `_safe_detect(text)` wraps `langdetect.detect()` with `LangDetectException` fallback to `"unknown"`, `get_chunker(text)` returns `RecursiveCharacterTextSplitter` with CJK (size=300, overlap=50, separators=[`"。"`,`"！"`,`"？"`,`"."`,`"\n"`,`""`]), RTL (size=400, overlap=60), or Latin (size=512, overlap=80, separators=[`"\n\n"`,`"\n"`,`". "`,`" "`,`""`]) config, `chunk_document(content, source)` filters empty strips
- [X] T027 [US2] Implement `IngestionPipeline` in `src/ingestion/pipeline.py`: `__init__` creates `PersistentClient` + `get_or_create_collection("multilingual_docs", {"hnsw:space":"cosine"})` + `MultilingualEmbedder.get()`, `ingest(content, source)` calls `chunk_document()`, batch-embeds with `embed_passages_batch()`, calls `collection.add(ids, embeddings, documents, metadatas)`, returns `{"chunks_indexed": N, "languages_detected": [...]}`
- [X] T028 [US2] Implement `POST /ingest` route in `src/api/routes/ingest.py`: accepts `files: list[UploadFile]`, reads each file with `await file.read()`, decodes UTF-8 `errors="ignore"`, calls `IngestionPipeline.ingest(content, source=file.filename)`, aggregates totals, returns `IngestResponse`; raises `HTTPException(422)` if no files or all files empty
- [X] T029 [US2] Register ingest router in `src/api/routes/__init__.py` and include in `src/api/main.py`

**Checkpoint**: US2 fully functional — `pytest tests/integration/test_ingestion_pipeline.py` passes. Full ingest + chat pipeline is end-to-end operational.

---

## Phase 5: User Story 3 — Conversational Chat Interface (Priority: P3)

**Goal**: A Streamlit web UI with document upload sidebar, multilingual chat, per-message source attribution, and latency display.

**Independent Test**: Open `http://localhost:8501`, upload a document via sidebar, ask a question in a different language, verify answer appears in query language with sources shown.

- [X] T030 [US3] Implement Streamlit chat UI in `frontend/app.py`: `API_URL = os.getenv("API_URL", "http://localhost:8000")`, sidebar with `st.file_uploader(accept_multiple_files=True)` and **Ingest** button that `POST`s to `/ingest` and shows chunks count + languages, `st.session_state.messages` list for chat history, `st.chat_input()` that `POST`s to `/chat` and appends `{role, content}` pairs, each assistant message followed by `st.caption(f"Language: {detected_query_language} | {latency_ms:.0f}ms")` and `st.expander("Sources")` showing `source_file`, `language`, `relevance_score`, first 300 chars of `content`

**Checkpoint**: US3 functional — full chat experience demonstrable in browser.

---

## Phase 6: User Story 4 — Health & Observability (Priority: P4)

**Goal**: Operator-visible health endpoint, per-stage timing logs, and auditable rerank scores on every response.

**Independent Test**: `curl http://localhost:8000/health` returns `{"status":"ok"}`; chat response JSON contains non-zero `latency_ms` and each source has non-zero `relevance_score`.

### Tests for User Story 4 ⚠️ Write FIRST — must FAIL before implementation

- [X] T031 [P] [US4] Write failing unit test for `/health` endpoint: `GET /health` returns HTTP 200, body is `{"status": "ok"}`, `Content-Type: application/json` in `tests/unit/test_health.py`

### Implementation for User Story 4

- [X] T032 [US4] Add structured per-stage timing logs in `src/core/embedder.py`, `src/core/retriever.py`, `src/core/reranker.py`, `src/core/generator.py`: each public method logs `f"[{module}] stage_name completed in {elapsed_ms:.1f}ms"` at INFO level using Python `logging` module
- [X] T033 [US4] Add `GROQ_API_KEY` startup validation in `src/api/main.py`: raise `RuntimeError` on startup if env var is missing or empty; add `HTTPException(500, detail="LLM provider unavailable")` catch in `src/api/routes/chat.py` for `groq.APIError`; add `HTTPException(500, detail="Vector store unavailable")` catch for `chromadb` exceptions in both routes

**Checkpoint**: US4 functional — health check passes, per-stage timings in logs, errors never reach the user as 500 stacktraces.

---

## Final Phase: Polish & Cross-Cutting Concerns

**Purpose**: Linting config, edge case hardening, validation completeness.

- [X] T034 [P] Create `pyproject.toml` with `[tool.ruff]` section: `line-length = 100`, `select = ["E", "F", "I"]`, `ignore = ["E501"]`, `target-version = "py311"`
- [X] T035 [P] Add input edge case handling in `src/ingestion/pipeline.py`: if `content.strip()` is empty after decode, return `{"chunks_indexed": 0, "languages_detected": []}` without calling ChromaDB; add batch size cap (max 100 chunks per `collection.add` call) to prevent OOM on large documents
- [X] T036 Add "no results" graceful handling in `src/api/routes/chat.py`: if `retriever.retrieve()` returns empty list, skip reranker and generator, return `ChatResponse` with `answer` set to a fallback phrase built by the generator (single LLM call with no context, asking it to say "no information found" in the detected query language), `sources=[]`, `latency_ms` measured

---

## Dependencies (Story Completion Order)

```
Phase 1 (Setup)
    │
    ▼
Phase 2 (Foundational) ──────────────────────────────────────┐
    │                                                         │
    ▼                                                         │
Phase 3 (US1 - P1) ──► MVP demonstrable here                 │
    │                                                         │
    ▼                                                         │
Phase 4 (US2 - P2) ──────────────────────────────────────────┤
    │                                                         │
    ├──────────────────────────┐                              │
    ▼                          ▼                              │
Phase 5 (US3 - P3)      Phase 6 (US4 - P4)  ◄───────────────┘
    │                          │
    └──────────┬───────────────┘
               ▼
         Final Phase (Polish)
```

**Note**: US3 (frontend) and US4 (observability) are independent of each other after US2 is complete and can be developed in parallel.

---

## Parallel Execution Examples

### Within Phase 3 (US1):
```
T012 (contract test) ──┐
T013 (integration test) ┤
T014 (embedder tests)   ├── All run in parallel (different files)
T015 (retriever tests)  ┤
T016 (reranker tests)  ─┘

T017 (embedder impl) ──┐
T018 (reranker impl) ──┘ → T019 (retriever) → T020 (generator) → T021 (chat route)
```

### Within Phase 4 (US2):
```
T023 (contract test) ──┐
T024 (integration test) ┼── All run in parallel
T025 (chunker tests) ──┘

T026 (chunker) → T027 (pipeline) → T028 (ingest route) → T029 (register)
```

### After Phase 4 completes:
```
Phase 5 (T030 - frontend) ──┐
Phase 6 (T031–T033)         ┼── Fully independent, run in parallel
Final Phase (T034–T036)  ───┘ ← can start T034 anytime after Phase 2
```

---

## Implementation Strategy

**Suggested MVP scope**: Phases 1 + 2 + 3 only (T001–T022, 22 tasks)

After Phase 3, you have:
- A working `POST /chat` endpoint that handles cross-lingual queries
- A working `GET /health` endpoint
- All constitution principles I, II, III, IV, V, VI enforced
- Integration-tested cross-lingual retrieval
- Docker Compose runnable (documents can be seeded manually via curl)

Phases 4–6 and Final add the ingestion UI, frontend, observability, and polish — but the core value proposition (cross-lingual RAG) is fully demonstrable after Phase 3.
