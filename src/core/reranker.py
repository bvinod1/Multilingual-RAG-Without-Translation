from __future__ import annotations

import logging
import time

from sentence_transformers import CrossEncoder

logger = logging.getLogger(__name__)

MODEL_NAME = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"


class MultilingualReranker:
    _instance: "MultilingualReranker | None" = None

    def __init__(self) -> None:
        logger.info("[reranker] Loading model %s", MODEL_NAME)
        self.model = CrossEncoder(MODEL_NAME, max_length=512)
        logger.info("[reranker] Model loaded")

    @classmethod
    def get(cls) -> "MultilingualReranker":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def rerank(
        self,
        query: str,
        candidates: list[dict],
        top_n: int = 3,
    ) -> list[dict]:
        if not candidates:
            return []

        start = time.time()
        pairs = [(query, c["content"]) for c in candidates]
        scores = self.model.predict(pairs)

        for candidate, score in zip(candidates, scores):
            candidate["rerank_score"] = float(score)

        candidates.sort(key=lambda x: x["rerank_score"], reverse=True)
        result = candidates[:top_n]

        elapsed = (time.time() - start) * 1000
        logger.info("[reranker] rerank completed in %.1fms", elapsed)
        return result
