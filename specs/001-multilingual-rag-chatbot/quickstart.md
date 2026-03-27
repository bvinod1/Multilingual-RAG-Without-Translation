# Quickstart: Multilingual RAG Chatbot

**Feature**: `001-multilingual-rag-chatbot`  
**Date**: 2026-03-27

---

## Prerequisites

- Docker and Docker Compose installed
- A free [Groq API key](https://console.groq.com) (no credit card required)
- ~3GB disk space for model weights (downloaded on first run)

---

## 1. Clone and configure

```bash
git clone <your-repo-url>
cd EPAM_Case_Study

# Create environment file — never commit this
cp .env.example .env
# Edit .env and add your key:
#   GROQ_API_KEY=gsk_...
```

---

## 2. Start with Docker Compose

```bash
docker compose up --build
```

On first start, the API container downloads model weights (~2.5GB):
- `intfloat/multilingual-e5-large-instruct` (~560MB)
- `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` (~117MB)

Subsequent starts reuse cached weights. The vector store persists in
`./chroma_db` across restarts.

**Services started**:
| Service | URL |
|---|---|
| API (FastAPI) | http://localhost:8000 |
| API docs (Swagger UI) | http://localhost:8000/docs |
| Chat UI (Streamlit) | http://localhost:8501 |

---

## 3. Verify the API is healthy

```bash
curl http://localhost:8000/health
# {"status": "ok"}
```

---

## 4. Ingest documents

Upload any documents in any language:

```bash
# Single file
curl -X POST http://localhost:8000/ingest \
  -F "files=@./my-english-doc.txt"

# Multiple files in different languages
curl -X POST http://localhost:8000/ingest \
  -F "files=@./english-report.txt" \
  -F "files=@./french-manual.txt" \
  -F "files=@./japanese-article.txt"
```

Response:
```json
{
  "chunks_indexed": 47,
  "languages_detected": ["en", "fr", "ja"]
}
```

---

## 5. Ask questions in any language

```bash
# Ask in French — documents may be in English
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"query": "Quelle est la politique de remboursement?", "top_k": 3}'

# Ask in Arabic — documents may be in Spanish
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"query": "ما هي سياسة الاسترداد؟", "top_k": 3}'

# Ask in English — documents may be in Japanese
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"query": "What is the return policy?", "top_k": 3}'
```

Response always contains:
- `answer` — in the same language as your question
- `sources` — the document chunks used (may be in a different language)
- `detected_query_language` — what language the system detected your query in
- `latency_ms` — full pipeline time in milliseconds

---

## 6. Use the chat UI

Open http://localhost:8501 in your browser.

1. Upload documents using the sidebar file uploader
2. Click **Ingest** — the system indexes them
3. Type a question in any language in the chat input
4. The answer appears in your language, with sources and latency shown

---

## Local development (without Docker)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export GROQ_API_KEY=gsk_...

# Start API
uvicorn src.api.main:app --reload --port 8000

# In a separate terminal, start UI
streamlit run frontend/app.py
```

---

## Run tests

```bash
# All tests
pytest tests/ -v

# Contract tests only (fast, no model inference)
pytest tests/contract/ -v

# Cross-lingual integration tests (requires model weights)
pytest tests/integration/ -v

# Unit tests only
pytest tests/unit/ -v
```

---

## Key design facts

| Fact | Detail |
|---|---|
| **No translation** | Zero translation API calls anywhere in the pipeline |
| **Cross-lingual retrieval** | French query finds English documents via shared embedding space |
| **Response language** | Always matches query language, controlled by LLM system prompt |
| **Chunking** | CJK (300 tokens), RTL (400 tokens), Latin (512 tokens) — no translation |
| **Vector store** | Single ChromaDB collection for all languages |
| **Free stack** | Groq (LLM), HuggingFace models (embedding + reranker), ChromaDB (vector DB) |
