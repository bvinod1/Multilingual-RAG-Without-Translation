"""Unit tests for the language-aware chunker — T025."""
from __future__ import annotations

import pytest
from unittest.mock import patch


CJK_TEXT = (
    "東京は日本の首都です。人口は約1400万人です。"
    "東京は世界最大の都市圏の一つです。多くの観光地があります。"
    "日本語は東アジアで話される言語です。"
)

RTL_TEXT = (
    "القاهرة هي عاصمة مصر. يبلغ عدد سكانها حوالي 10 ملايين نسمة. "
    "القاهرة هي أكبر مدينة في إفريقيا. تقع على ضفاف نهر النيل."
)

LATIN_TEXT = (
    "The quick brown fox jumps over the lazy dog. "
    "This is a standard English sentence used for testing. "
    "Lorem ipsum dolor sit amet, consectetur adipiscing elit. "
    "Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua."
)


@pytest.fixture(autouse=True)
def reset_langdetect():
    yield


def test_cjk_text_uses_small_chunk_size():
    """CJK text must use chunk_size=300."""
    with patch("src.ingestion.chunker.detect", return_value="ja"):
        from src.ingestion.chunker import get_chunker
        chunker = get_chunker(CJK_TEXT)
    assert chunker._chunk_size == 300


def test_cjk_chunker_uses_cjk_separators():
    """CJK chunker must include '。' as a separator."""
    with patch("src.ingestion.chunker.detect", return_value="ja"):
        from src.ingestion.chunker import get_chunker
        chunker = get_chunker(CJK_TEXT)
    assert "。" in chunker._separators


def test_rtl_text_uses_medium_chunk_size():
    """RTL text must use chunk_size=400."""
    with patch("src.ingestion.chunker.detect", return_value="ar"):
        from src.ingestion.chunker import get_chunker
        chunker = get_chunker(RTL_TEXT)
    assert chunker._chunk_size == 400


def test_latin_text_uses_large_chunk_size():
    """Latin text must use chunk_size=512."""
    with patch("src.ingestion.chunker.detect", return_value="en"):
        from src.ingestion.chunker import get_chunker
        chunker = get_chunker(LATIN_TEXT)
    assert chunker._chunk_size == 512


def test_empty_chunks_are_discarded():
    """chunk_document must not return empty or whitespace-only chunks."""
    with patch("src.ingestion.chunker.detect", return_value="en"):
        from src.ingestion.chunker import chunk_document
        chunks = chunk_document(LATIN_TEXT, "test.txt")
    assert all(c["content"].strip() for c in chunks)
    assert len(chunks) > 0


def test_langdetect_failure_falls_back_to_latin():
    """When langdetect raises LangDetectException, chunker must fall back to Latin (512)."""
    from langdetect import LangDetectException

    with patch("src.ingestion.chunker.detect", side_effect=LangDetectException(0, "err")):
        from src.ingestion.chunker import get_chunker
        chunker = get_chunker("Some ambiguous text.")
    assert chunker._chunk_size == 512


def test_chunk_document_includes_source_and_language():
    """Each chunk must have content, source, and language fields."""
    with patch("src.ingestion.chunker.detect", return_value="en"):
        from src.ingestion.chunker import chunk_document
        chunks = chunk_document(LATIN_TEXT, "source.txt")
    for chunk in chunks:
        assert "content" in chunk
        assert "source" in chunk
        assert "language" in chunk
        assert chunk["source"] == "source.txt"


def test_empty_input_returns_no_chunks():
    """Empty content must produce zero chunks."""
    with patch("src.ingestion.chunker.detect", return_value="en"):
        from src.ingestion.chunker import chunk_document
        chunks = chunk_document("   ", "empty.txt")
    assert chunks == []
