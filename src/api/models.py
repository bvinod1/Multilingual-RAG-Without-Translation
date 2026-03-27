from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    session_id: Optional[str] = Field(default=None, max_length=64)


class Source(BaseModel):
    content: str
    source_file: str
    language: str
    relevance_score: float


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    detected_query_language: str
    latency_ms: float


class IngestResponse(BaseModel):
    chunks_indexed: int
    languages_detected: list[str]


class HealthResponse(BaseModel):
    status: Literal["ok"]
