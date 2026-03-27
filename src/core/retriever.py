from __future__ import annotations

import logging
import os
import time

import chromadb

from src.core.embedder import MultilingualEmbedder

logger = logging.getLogger(__name__)

COLLECTION_NAME = "multilingual_docs"


class MultilingualRetriever:
    def __init__(self) -> None:
        db_path = os.environ.get("CHROMA_DB_PATH", "./chroma_db")
        self._client = chromadb.PersistentClient(path=db_path)
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        self._embedder = MultilingualEmbedder.get()
        logger.info("[retriever] Initialised with collection '%s'", COLLECTION_NAME)

    def retrieve(self, query: str, top_k: int = 10) -> list[dict]:
        start = time.time()

        query_vec = self._embedder.embed_query(query)

        results = self._collection.query(
            query_embeddings=[query_vec],
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
        )

        output = [
            {
                "content": doc,
                "source_file": meta["source_file"],
                "language": meta["language"],
                "score": 1.0 - dist,  # cosine similarity from cosine distance
            }
            for doc, meta, dist in zip(
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0],
            )
        ]

        elapsed = (time.time() - start) * 1000
        logger.info(
            "[retriever] retrieve returned %d results in %.1fms", len(output), elapsed
        )
        return output
