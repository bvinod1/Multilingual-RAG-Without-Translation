from __future__ import annotations

import time

import groq as groq_lib
from fastapi import APIRouter, HTTPException
from langdetect import detect, LangDetectException

from src.api.models import ChatRequest, ChatResponse, Source
from src.core.generator import MultilingualGenerator
from src.core.reranker import MultilingualReranker
from src.core.retriever import MultilingualRetriever

router = APIRouter()

retriever = MultilingualRetriever()
reranker = MultilingualReranker.get()
generator = MultilingualGenerator()


def _safe_detect(text: str) -> str:
    try:
        return detect(text)
    except LangDetectException:
        return "unknown"


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    start = time.time()

    try:
        raw = retriever.retrieve(request.query, top_k=request.top_k * 2)
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Vector store unavailable") from exc

    detected_language = _safe_detect(request.query)

    if not raw:
        try:
            fallback_answer = generator.generate(request.query, [])
        except groq_lib.APIError as exc:
            raise HTTPException(status_code=500, detail="LLM provider unavailable") from exc
        return ChatResponse(
            answer=fallback_answer,
            sources=[],
            detected_query_language=detected_language,
            latency_ms=(time.time() - start) * 1000,
        )

    top_chunks = reranker.rerank(request.query, raw, top_n=request.top_k)

    try:
        answer = generator.generate(request.query, top_chunks)
    except groq_lib.APIError as exc:
        raise HTTPException(status_code=500, detail="LLM provider unavailable") from exc

    return ChatResponse(
        answer=answer,
        sources=[
            Source(
                content=c["content"],
                source_file=c["source_file"],
                language=c["language"],
                relevance_score=c.get("rerank_score", c.get("score", 0.0)),
            )
            for c in top_chunks
        ],
        detected_query_language=detected_language,
        latency_ms=(time.time() - start) * 1000,
    )
