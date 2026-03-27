from __future__ import annotations

import logging
import os
import uuid

import chromadb

from src.core.embedder import MultilingualEmbedder
from src.ingestion.chunker import chunk_document

logger = logging.getLogger(__name__)

COLLECTION_NAME = "multilingual_docs"
BATCH_SIZE = 100


class IngestionPipeline:
    def __init__(self) -> None:
        db_path = os.environ.get("CHROMA_DB_PATH", "./chroma_db")
        self._client = chromadb.PersistentClient(path=db_path)
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        self._embedder = MultilingualEmbedder.get()
        logger.info("[pipeline] IngestionPipeline initialised")

    def ingest(self, content: str, source: str) -> dict:
        if not content.strip():
            logger.info("[pipeline] Empty content for '%s', skipping", source)
            return {"chunks_indexed": 0, "languages_detected": []}

        chunks = chunk_document(content, source)
        if not chunks:
            return {"chunks_indexed": 0, "languages_detected": []}

        languages = list({c["language"] for c in chunks})
        texts = [c["content"] for c in chunks]

        # Process in batches to prevent OOM on large documents
        indexed = 0
        for batch_start in range(0, len(chunks), BATCH_SIZE):
            batch_chunks = chunks[batch_start : batch_start + BATCH_SIZE]
            batch_texts = texts[batch_start : batch_start + BATCH_SIZE]

            embeddings = self._embedder.embed_passages_batch(batch_texts)

            self._collection.add(
                ids=[str(uuid.uuid4()) for _ in batch_chunks],
                embeddings=embeddings.tolist(),
                documents=batch_texts,
                metadatas=[
                    {"source_file": c["source"], "language": c["language"]}
                    for c in batch_chunks
                ],
            )
            indexed += len(batch_chunks)
            logger.info("[pipeline] Indexed batch %d/%d chunks", indexed, len(chunks))

        return {"chunks_indexed": indexed, "languages_detected": languages}
