"""Tests for backend/docx_parser.py — FR-005 Word document paragraph extraction."""

import os
import sys
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import docx as docxlib  # noqa: E402 (python-docx)

from docx_parser import ParagraphRecord, parse_docx  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_docx(tmp_path, paragraphs: list[str]) -> str:
    """Create a real .docx file with the given paragraph texts and return its path."""
    doc = docxlib.Document()
    # Remove any default empty paragraph that python-docx adds to a blank document
    for p in list(doc.paragraphs):
        p._element.getparent().remove(p._element)
    for text in paragraphs:
        doc.add_paragraph(text)
    path = str(tmp_path / "test.docx")
    doc.save(path)
    return path


# ---------------------------------------------------------------------------
# parse_docx
# ---------------------------------------------------------------------------


def test_tc008_extracts_paragraph_text(tmp_path):
    """TC-008: parse_docx returns ParagraphRecords with the correct text (AC-3)."""
    texts = ["Radiology findings.", "No acute findings.", "Impression: Normal."]
    path = _make_docx(tmp_path, texts)

    records = parse_docx(path)

    extracted = [r.text for r in records]
    assert extracted == texts


def test_tc009_assigns_sequential_zero_based_indices(tmp_path):
    """TC-009: paragraph_index values are sequential starting from 0 (AC-3)."""
    texts = ["First", "Second", "Third"]
    path = _make_docx(tmp_path, texts)

    records = parse_docx(path)

    assert [r.paragraph_index for r in records] == list(range(len(texts)))


def test_tc010_raises_file_not_found_for_missing_file(tmp_path):
    """TC-010: parse_docx raises FileNotFoundError for a non-existent path."""
    missing = str(tmp_path / "missing.docx")
    with pytest.raises(FileNotFoundError, match="DOCX file not found"):
        parse_docx(missing)


def test_tc011_propagates_docx_exceptions(tmp_path):
    """TC-011: Exceptions from python-docx propagate to the caller (edge case)."""
    # Create a dummy file so the file-existence check passes
    dummy = tmp_path / "locked.docx"
    dummy.write_bytes(b"not a real docx")

    with patch("docx_parser.docx.Document", side_effect=Exception("password-protected")):
        with pytest.raises(Exception, match="password-protected"):
            parse_docx(str(dummy))


def test_tc012_paragraph_record_is_dataclass():
    """TC-012: ParagraphRecord stores paragraph_index and text as attributes."""
    record = ParagraphRecord(paragraph_index=3, text="Sample text")
    assert record.paragraph_index == 3
    assert record.text == "Sample text"
