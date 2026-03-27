from __future__ import annotations

from fastapi import APIRouter, HTTPException, UploadFile, File

from src.api.models import IngestResponse
from src.ingestion.pipeline import IngestionPipeline

router = APIRouter()

pipeline = IngestionPipeline()


@router.post("/ingest", response_model=IngestResponse)
async def ingest(files: list[UploadFile] = File(...)) -> IngestResponse:
    if not files:
        raise HTTPException(status_code=422, detail="At least one file must be provided.")

    total_chunks = 0
    all_languages: set[str] = set()

    for upload in files:
        raw = await upload.read()
        content = raw.decode("utf-8", errors="ignore")

        try:
            result = pipeline.ingest(content, source=upload.filename or "unknown")
        except Exception as exc:
            raise HTTPException(
                status_code=500, detail="Vector store unavailable"
            ) from exc

        total_chunks += result["chunks_indexed"]
        all_languages.update(result["languages_detected"])

    return IngestResponse(
        chunks_indexed=total_chunks,
        languages_detected=list(all_languages),
    )
