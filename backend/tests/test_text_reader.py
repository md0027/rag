"""Tests for backend/text_reader.py — FR-006 UTF-8 plain text reading."""

import logging
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from text_reader import read_text_file  # noqa: E402


# ---------------------------------------------------------------------------
# read_text_file
# ---------------------------------------------------------------------------


def test_tc013_reads_utf8_content_correctly(tmp_path):
    """TC-013: read_text_file returns the full text of a valid UTF-8 file (AC-4)."""
    content = "Radiology report — CT scan findings.\nNo acute abnormality."
    (tmp_path / "notes.txt").write_text(content, encoding="utf-8")

    result = read_text_file(str(tmp_path / "notes.txt"))

    assert result == content


def test_tc014_returns_empty_string_for_zero_byte_file(tmp_path):
    """TC-014: read_text_file returns '' for a zero-byte file (edge case)."""
    (tmp_path / "empty.txt").write_bytes(b"")

    result = read_text_file(str(tmp_path / "empty.txt"))

    assert result == ""


def test_tc015_raises_file_not_found_for_missing_file(tmp_path):
    """TC-015: read_text_file raises FileNotFoundError for a non-existent path."""
    missing = str(tmp_path / "missing.txt")
    with pytest.raises(FileNotFoundError, match="Text file not found"):
        read_text_file(missing)


def test_tc016_logs_warning_on_encoding_error(tmp_path, caplog):
    """TC-016: A WARNING is logged when a non-UTF-8 byte sequence is encountered (AC-5)."""
    (tmp_path / "bad.txt").write_bytes(b"Hello \xff World")

    with caplog.at_level(logging.WARNING, logger="text_reader"):
        read_text_file(str(tmp_path / "bad.txt"))

    assert any("Encoding error" in record.message for record in caplog.records)


def test_tc017_returns_content_with_replacement_chars(tmp_path):
    """TC-017: Non-UTF-8 files are returned with replacement chars, no exception (AC-5)."""
    (tmp_path / "bad.txt").write_bytes(b"Hello \xff World")

    result = read_text_file(str(tmp_path / "bad.txt"))

    assert isinstance(result, str)
    assert len(result) > 0
    assert "Hello" in result
    assert "World" in result
