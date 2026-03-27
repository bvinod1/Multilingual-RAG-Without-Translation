from __future__ import annotations

import logging

import numpy as np
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

MODEL_NAME = "intfloat/multilingual-e5-large-instruct"


class MultilingualEmbedder:
    _instance: "MultilingualEmbedder | None" = None

    def __init__(self) -> None:
        logger.info("[embedder] Loading model %s on CPU", MODEL_NAME)
        self.model = SentenceTransformer(MODEL_NAME, device="cpu")
        logger.info("[embedder] Model loaded")

    @classmethod
    def get(cls) -> "MultilingualEmbedder":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def embed_query(self, text: str) -> list[float]:
        import time

        start = time.time()
        vec = self.model.encode(f"query: {text}", normalize_embeddings=True)
        elapsed = (time.time() - start) * 1000
        logger.info("[embedder] embed_query completed in %.1fms", elapsed)
        return vec.tolist()

    def embed_passage(self, text: str) -> list[float]:
        import time

        start = time.time()
        vec = self.model.encode(f"passage: {text}", normalize_embeddings=True)
        elapsed = (time.time() - start) * 1000
        logger.info("[embedder] embed_passage completed in %.1fms", elapsed)
        return vec.tolist()

    def embed_passages_batch(self, texts: list[str]) -> np.ndarray:
        import time

        start = time.time()
        prefixed = [f"passage: {t}" for t in texts]
        vecs = self.model.encode(
            prefixed, normalize_embeddings=True, batch_size=32, show_progress_bar=False
        )
        elapsed = (time.time() - start) * 1000
        logger.info(
            "[embedder] embed_passages_batch (%d texts) completed in %.1fms",
            len(texts),
            elapsed,
        )
        return vecs
