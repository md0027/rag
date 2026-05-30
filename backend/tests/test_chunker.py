"""
test_chunker.py — Unit tests for backend/chunker.py.

Coverage:
  TC-001  ChunkRecord dataclass structure
  TC-002  Empty string → []
  TC-003  Whitespace-only → []
  TC-004  Short text (≤ max_tokens) → single chunk
  TC-005  Single chunk metadata (chunk_index, token_count, section)
  TC-006  Long text → multiple chunks
  TC-007  50-token overlap: last N of chunk[k] == first N of chunk[k+1]
  TC-008  Section header detected in chunk.section
  TC-009  Section boundary preferred over sentence boundary for split
  TC-010  Sentence boundary fallback when no section header in window
  TC-011  Hard split: WARNING logged when no boundary found
  TC-012  Case-insensitive section header detection ("findings" → "FINDINGS")
  TC-013  Custom tokenize_fn accepted and applied
  TC-014  chunk_index values are sequential 0-based
"""

import logging
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from chunker import (
    ChunkRecord,
    _detect_section,
    _find_section_starts,
    _find_sentence_ends,
    chunk_text,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_words(count: int, prefix: str = "word") -> str:
    """Return a string of ``count`` space-separated words with no punctuation."""
    return " ".join(f"{prefix}{i}" for i in range(count))


def _make_sentences(num_sentences: int, words_per_sentence: int = 9) -> str:
    """Return text with ``num_sentences`` sentences.

    Each sentence contains ``words_per_sentence`` plain words followed by the
    token ``end.`` so every sentence occupies ``words_per_sentence + 1`` tokens
    when word-split.  Sentence-ending tokens are at indices::

        words_per_sentence, 2*(words_per_sentence+1)-1, ...
    """
    sentences = [
        " ".join([f"w{i}_{j}" for j in range(words_per_sentence)]) + " end."
        for i in range(num_sentences)
    ]
    return " ".join(sentences)


# ---------------------------------------------------------------------------
# TC-001 — ChunkRecord dataclass structure
# ---------------------------------------------------------------------------


class TestChunkRecordStructure:
    def test_tc001_fields_are_accessible_and_assignable(self):
        """TC-001: ChunkRecord can be constructed and all four fields read back."""
        record = ChunkRecord(
            chunk_index=3,
            text="sample text",
            token_count=2,
            section="FINDINGS",
        )
        assert record.chunk_index == 3
        assert record.text == "sample text"
        assert record.token_count == 2
        assert record.section == "FINDINGS"


# ---------------------------------------------------------------------------
# TC-002, TC-003 — Empty / whitespace input
# ---------------------------------------------------------------------------


class TestEmptyInput:
    def test_tc002_empty_string_returns_empty_list(self):
        """TC-002: Empty string → []."""
        assert chunk_text("") == []

    def test_tc003_whitespace_only_returns_empty_list(self):
        """TC-003: Whitespace-only string → []."""
        assert chunk_text("   \n\t  ") == []


# ---------------------------------------------------------------------------
# TC-004, TC-005 — Short text (single chunk)
# ---------------------------------------------------------------------------


class TestShortText:
    def test_tc004_short_text_returns_exactly_one_chunk(self):
        """TC-004: Text with token count ≤ max_tokens returns a single chunk."""
        text = _make_words(10)
        chunks = chunk_text(text, max_tokens=50)
        assert len(chunks) == 1

    def test_tc004_chunk_text_matches_stripped_input(self):
        """TC-004: The single chunk's text equals the stripped input."""
        text = "  hello world  "
        chunks = chunk_text(text, max_tokens=50)
        assert chunks[0].text == text.strip()

    def test_tc005_single_chunk_metadata_chunk_index(self):
        """TC-005: Single chunk has chunk_index == 0 (AC-6)."""
        chunks = chunk_text(_make_words(5), max_tokens=50)
        assert chunks[0].chunk_index == 0

    def test_tc005_single_chunk_metadata_token_count(self):
        """TC-005: Single chunk token_count matches the word count (AC-6)."""
        text = _make_words(8)
        chunks = chunk_text(text, max_tokens=50)
        assert chunks[0].token_count == 8

    def test_tc005_single_chunk_metadata_section_none_for_plain_text(self):
        """TC-005: Single chunk section is None when no section header present (AC-6)."""
        chunks = chunk_text(_make_words(5), max_tokens=50)
        assert chunks[0].section is None


# ---------------------------------------------------------------------------
# TC-006 — Long text produces multiple chunks
# ---------------------------------------------------------------------------


class TestLongText:
    def test_tc006_long_text_produces_multiple_chunks(self):
        """TC-006: Text > max_tokens produces ≥ 2 chunks."""
        text = _make_sentences(25, 9)  # 25 × 10 = 250 tokens
        chunks = chunk_text(text, max_tokens=50, overlap_tokens=10)
        assert len(chunks) >= 2

    def test_tc006_no_chunk_exceeds_max_tokens(self):
        """TC-006: Every chunk's token_count ≤ max_tokens."""
        text = _make_sentences(30, 9)  # 30 × 10 = 300 tokens
        chunks = chunk_text(text, max_tokens=60, overlap_tokens=10)
        for chunk in chunks:
            assert chunk.token_count <= 60


# ---------------------------------------------------------------------------
# TC-007 — 50-token overlap invariant
# ---------------------------------------------------------------------------


class TestOverlap:
    def test_tc007_consecutive_chunks_share_overlap_tokens(self):
        """TC-007: last N tokens of chunk[k] == first N tokens of chunk[k+1] (AC-2)."""
        # 20 sentences × 10 tokens = 200 tokens, no section headers
        text = _make_sentences(20, 9)
        overlap = 10
        chunks = chunk_text(text, max_tokens=50, overlap_tokens=overlap)
        assert len(chunks) >= 2
        for k in range(len(chunks) - 1):
            tail = chunks[k].text.split()[-overlap:]
            head = chunks[k + 1].text.split()[:overlap]
            assert tail == head, (
                f"Chunk {k} tail {tail!r} != chunk {k + 1} head {head!r}"
            )


# ---------------------------------------------------------------------------
# TC-008 — Section header in chunk.section
# ---------------------------------------------------------------------------


class TestSectionDetection:
    def test_tc008_section_header_detected_in_chunk_section(self):
        """TC-008: Chunk containing 'FINDINGS:' reports section='FINDINGS' (AC-6)."""
        text = "FINDINGS: normal chest X-ray no acute pathology identified."
        chunks = chunk_text(text, max_tokens=50)
        assert chunks[0].section == "FINDINGS"

    def test_tc008_impression_header_detected(self):
        """TC-008: 'IMPRESSION:' header is also recognised."""
        text = "IMPRESSION: no acute cardiopulmonary process."
        chunks = chunk_text(text, max_tokens=50)
        assert chunks[0].section == "IMPRESSION"

    def test_tc008_no_header_gives_none(self):
        """TC-008: Text without a section header produces section=None."""
        text = "Normal study without significant findings."
        chunks = chunk_text(text, max_tokens=50)
        assert chunks[0].section is None


# ---------------------------------------------------------------------------
# TC-009 — Section boundary preferred over sentence boundary
# ---------------------------------------------------------------------------


class TestSectionBoundaryPreference:
    def test_tc009_split_placed_before_section_header(self):
        """TC-009: Split occurs before the section header when it falls within the
        boundary search window (AC-3).

        Layout:
          tokens[0..494]  = 495 plain words (no sentence punctuation)
          token[495]      = "FINDINGS"  ← within search window [462..511]
          tokens[496..595] = 100 more plain words

        Expected: chunk 0 ends at token index 495 (excludes FINDINGS).
        """
        preamble = _make_words(495)
        suffix = _make_words(100, prefix="sfx")
        text = preamble + " FINDINGS " + suffix

        chunks = chunk_text(text, max_tokens=512, overlap_tokens=50)
        assert len(chunks) >= 2
        first_chunk_words = chunks[0].text.split()
        # Chunk 0 must NOT include "FINDINGS"
        assert "FINDINGS" not in first_chunk_words
        # Chunk 1 must start with or contain "FINDINGS"
        second_chunk_words = chunks[1].text.split()
        assert "FINDINGS" in second_chunk_words


# ---------------------------------------------------------------------------
# TC-010 — Sentence boundary fallback
# ---------------------------------------------------------------------------


class TestSentenceBoundaryFallback:
    def test_tc010_chunk_ends_at_sentence_boundary_when_no_section_header(self):
        """TC-010: Split falls on a sentence ending token when no section header
        is present in the search window (AC-4).

        _make_sentences(55, 9) → 55 × 10 = 550 tokens, sentence ends at
        tokens 9, 19, 29, ...  With max_tokens=512, boundary search from ~511
        back to ~462 will find the sentence end at token 509 (sentence 50).
        """
        text = _make_sentences(55, 9)  # 550 tokens total
        chunks = chunk_text(text, max_tokens=512, overlap_tokens=50)
        assert len(chunks) >= 2
        # The first chunk should end on a sentence-ending token ("end.")
        last_token_of_chunk0 = chunks[0].text.split()[-1]
        assert last_token_of_chunk0.endswith("."), (
            f"Expected chunk 0 to end on a sentence-ending token, got {last_token_of_chunk0!r}"
        )


# ---------------------------------------------------------------------------
# TC-011 — Hard split warning
# ---------------------------------------------------------------------------


class TestHardSplit:
    def test_tc011_warning_logged_when_no_boundary_found(self, caplog):
        """TC-011: A WARNING is logged when no sentence or section boundary is
        found within the search window (edge case).
        """
        # Pure word list: no ., !, ? and no section headers → forces hard split
        text = _make_words(600)
        with caplog.at_level(logging.WARNING, logger="chunker"):
            chunks = chunk_text(text, max_tokens=512, overlap_tokens=50)
        assert len(chunks) >= 2
        warning_records = [r for r in caplog.records if r.levelno == logging.WARNING]
        assert warning_records, "Expected at least one WARNING for hard split"

    def test_tc011_chunks_still_produced_after_hard_split(self, caplog):
        """TC-011: Hard split does not abort chunking; all tokens are covered."""
        text = _make_words(600)
        with caplog.at_level(logging.WARNING, logger="chunker"):
            chunks = chunk_text(text, max_tokens=512, overlap_tokens=50)
        total_new_tokens = sum(c.token_count for c in chunks)
        # With overlap, total counted tokens > 600; at minimum the first chunk
        # alone covers 512 tokens so total must exceed 600.
        assert total_new_tokens >= 600


# ---------------------------------------------------------------------------
# TC-012 — Case-insensitive section header detection
# ---------------------------------------------------------------------------


class TestCaseInsensitiveSection:
    def test_tc012_lowercase_header_normalised_to_uppercase(self):
        """TC-012: 'findings' in lower-case maps to section='FINDINGS' (edge case)."""
        text = "findings: normal chest radiograph no acute abnormality."
        chunks = chunk_text(text, max_tokens=50)
        assert chunks[0].section == "FINDINGS"

    def test_tc012_mixed_case_header_normalised(self):
        """TC-012: 'Impression' in title-case maps to section='IMPRESSION'."""
        text = "Impression: no acute cardiopulmonary process."
        chunks = chunk_text(text, max_tokens=50)
        assert chunks[0].section == "IMPRESSION"

    def test_tc012_section_with_colon_detected_at_split(self):
        """TC-012: 'TECHNIQUE:' (with colon) is detected as a section boundary."""
        # 'TECHNIQUE:' appears as a single word-split token ending with ':'
        # _find_section_starts strips non-alpha, so 'TECHNIQUE' matches.
        preamble = _make_words(495)
        suffix = _make_words(60, prefix="s")
        text = preamble + " TECHNIQUE: " + suffix
        chunks = chunk_text(text, max_tokens=512, overlap_tokens=50)
        assert len(chunks) >= 2
        first_words = chunks[0].text.split()
        assert "TECHNIQUE:" not in first_words


# ---------------------------------------------------------------------------
# TC-013 — Custom tokenize_fn
# ---------------------------------------------------------------------------


class TestCustomTokenizeFn:
    def test_tc013_custom_tokenizer_is_used_for_token_counting(self):
        """TC-013: An injected tokenize_fn is called and its output drives chunk sizing."""

        def char_tokenize(text: str):
            """Character-level tokenizer: each character is one token."""
            return list(text)

        text = "abcdefghij"  # 10 chars → 10 tokens under char_tokenize
        chunks = chunk_text(text, max_tokens=5, overlap_tokens=2, tokenize_fn=char_tokenize)
        # With max_tokens=5 and 10 chars, we expect more than one chunk
        assert len(chunks) >= 2
        # token_count of first chunk should be ≤ 5
        assert chunks[0].token_count <= 5

    def test_tc013_default_tokenizer_used_when_none(self):
        """TC-013: tokenize_fn=None falls back to whitespace word-split."""
        text = "hello world foo bar"
        chunks = chunk_text(text, max_tokens=10, tokenize_fn=None)
        assert len(chunks) == 1
        assert chunks[0].token_count == 4  # 4 space-separated words


# ---------------------------------------------------------------------------
# TC-014 — Sequential 0-based chunk_index
# ---------------------------------------------------------------------------


class TestChunkIndexOrdering:
    def test_tc014_chunk_indices_are_sequential_zero_based(self):
        """TC-014: chunk_index values form a 0-based contiguous sequence (AC-6)."""
        text = _make_sentences(30, 9)  # 300 tokens
        chunks = chunk_text(text, max_tokens=60, overlap_tokens=10)
        assert len(chunks) >= 3
        assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
