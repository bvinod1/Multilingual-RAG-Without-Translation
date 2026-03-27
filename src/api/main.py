import os

from fastapi import FastAPI

from src.api.models import HealthResponse
from src.api.routes import chat as chat_router
from src.api.routes import ingest as ingest_router

app = FastAPI(
    title="Multilingual RAG API",
    description=(
        "Cross-lingual retrieval-augmented generation chatbot. "
        "Users query in any language; documents may be in any language. "
        "No translation occurs at any stage."
    ),
    version="1.0.0",
    docs_url="/docs",
    openapi_url="/openapi.json",
)


@app.on_event("startup")
async def _validate_env() -> None:
    api_key = os.environ.get("GROQ_API_KEY", "")
    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY environment variable is not set. "
            "Set it before starting the server."
        )


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


app.include_router(chat_router.router)
app.include_router(ingest_router.router)

