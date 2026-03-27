from __future__ import annotations

from langdetect import detect, LangDetectException
from langchain_text_splitters import RecursiveCharacterTextSplitter

CJK_LANGS = {"zh-cn", "zh-tw", "ja", "ko"}
RTL_LANGS = {"ar", "he", "fa", "ur"}


def _safe_detect(text: str) -> str:
    try:
        return detect(text[:500])
    except LangDetectException:
        return "unknown"


def get_chunker(text: str) -> RecursiveCharacterTextSplitter:
    try:
        lang = detect(text[:500])
    except LangDetectException:
        lang = "unknown"

    if lang in CJK_LANGS:
        return RecursiveCharacterTextSplitter(
            chunk_size=300,
            chunk_overlap=50,
            separators=["。", "！", "？", ".", "\n", ""],
        )
    elif lang in RTL_LANGS:
        return RecursiveCharacterTextSplitter(
            chunk_size=400,
            chunk_overlap=60,
            separators=[".", "\n", " ", ""],
        )
    else:
        return RecursiveCharacterTextSplitter(
            chunk_size=512,
            chunk_overlap=80,
            separators=["\n\n", "\n", ". ", " ", ""],
        )


def chunk_document(content: str, source: str) -> list[dict]:
    if not content.strip():
        return []

    chunker = get_chunker(content)
    raw_chunks = chunker.split_text(content)
    lang = _safe_detect(content)

    return [
        {"content": chunk, "source": source, "language": lang}
        for chunk in raw_chunks
        if chunk.strip()
    ]
