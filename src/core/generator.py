from __future__ import annotations

import logging
import os
import time

from groq import Groq

logger = logging.getLogger(__name__)

MODEL = "llama-3.3-70b-versatile"

SYSTEM_PROMPT = """You are a multilingual assistant with access to documents in multiple languages.

Rules (NEVER break these):
1. ALWAYS respond in the EXACT same language as the user's question.
2. The retrieved context may be in a DIFFERENT language — that is expected. \
Read it, understand it, and answer in the user's language.
3. Base your answer strictly on the provided context.
4. If the context is insufficient, say so — in the user's language.
5. Cite the source file when using information from context.
6. Do NOT mention that the documents are in a different language unless asked."""


class MultilingualGenerator:
    def __init__(self) -> None:
        api_key = os.environ.get("GROQ_API_KEY", "")
        self._client = Groq(api_key=api_key)
        logger.info("[generator] Groq client initialised with model %s", MODEL)

    def generate(self, query: str, context_chunks: list[dict]) -> str:
        start = time.time()

        if context_chunks:
            context = "\n\n---\n\n".join(
                f"[Source: {c['source_file']} | Language: {c['language']}]\n{c['content']}"
                for c in context_chunks
            )
            user_content = f"Context:\n{context}\n\nQuestion: {query}"
        else:
            user_content = (
                f"Question: {query}\n\n"
                "(No relevant documents were found. "
                "Please indicate that no relevant information is available — "
                "respond in the same language as the question.)"
            )

        response = self._client.chat.completions.create(
            model=MODEL,
            temperature=0.1,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
        )

        answer = response.choices[0].message.content or ""
        elapsed = (time.time() - start) * 1000
        logger.info("[generator] generate completed in %.1fms", elapsed)
        return answer
