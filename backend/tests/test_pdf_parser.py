"""Tests for backend/pdf_parser.py — FR-002/FR-004 PDF text extraction and OCR fallback."""

import logging
import os
import sys
from unittest.mock import patch

import fitz
import pytest
import pytesseract

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pdf_parser import PageRecord, parse_pdf  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_pdf(tmp_path, pages: list, name: str = "test.pdf") -> str:
    """Create a real PDF file with the given pages.

    Each element in *pages* is inserted as text into a new page.
    An empty string creates a blank (no-text) page, simulating a scanned page.
    """
    doc = fitz.open()
    for text in pages:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text, fontsize=12)
    path = str(tmp_path / name)
    doc.save(path)
    doc.close()
    return path


# ---------------------------------------------------------------------------
# PageRecord
# ---------------------------------------------------------------------------


def test_tc001_page_record_stores_attributes():
    """TC-001: PageRecord correctly stores page_num, text, and ocr_used."""
    record = PageRecord(page_num=3, text="some text", ocr_used=False)
    assert record.page_num == 3
    assert record.text == "some text"
    assert record.ocr_used is False


# ---------------------------------------------------------------------------
# parse_pdf — digital pages (no OCR)
# ---------------------------------------------------------------------------


def test_tc002_extracts_text_from_single_page_pdf(tmp_path):
    """TC-002: parse_pdf returns the selectable text from a 1-page PDF (AC-1)."""
    content = "Radiology findings: No acute abnormality detected."
    path = _make_pdf(tmp_path, [content])

    records = parse_pdf(path)

    assert len(records) == 1
    assert content in records[0].text


def test_tc003_returns_one_based_page_numbers(tmp_path):
    """TC-003: parse_pdf uses 1-based page numbers in PageRecord (AC-1)."""
    path = _make_pdf(tmp_path, ["First page content here.", "Second page content."])

    records = parse_pdf(path)

    assert records[0].page_num == 1
    assert records[1].page_num == 2


def test_tc004_multipage_pdf_preserves_page_order(tmp_path):
    """TC-004: Multi-page PDF returns records sequentially in page order (AC-4)."""
    path = _make_pdf(tmp_path, ["Page one text.", "Page two text.", "Page three text."])

    records = parse_pdf(path)

    assert len(records) == 3
    assert [r.page_num for r in records] == [1, 2, 3]


def test_tc005_selectable_text_sets_ocr_used_false(tmp_path):
    """TC-005: Pages with sufficient selectable text have ocr_used=False (AC-2)."""
    path = _make_pdf(tmp_path, ["Sufficient selectable text for direct extraction."])

    records = parse_pdf(path)

    assert records[0].ocr_used is False


# ---------------------------------------------------------------------------
# parse_pdf — OCR path
# ---------------------------------------------------------------------------


def test_tc006_blank_page_triggers_ocr(tmp_path):
    """TC-006: A blank page (no selectable text) triggers OCR with ocr_used=True (AC-2)."""
    path = _make_pdf(tmp_path, [""])  # blank page — page.get_text() returns ""

    with patch("pdf_parser._run_ocr", return_value=("ocr output text", 85.0)):
        records = parse_pdf(path)

    assert records[0].ocr_used is True


def test_tc007_ocr_result_stored_in_record_text(tmp_path):
    """TC-007: OCR text returned by _run_ocr is stored in PageRecord.text (AC-3)."""
    path = _make_pdf(tmp_path, [""])

    with patch("pdf_parser._run_ocr", return_value=("CT scan findings text", 90.0)):
        records = parse_pdf(path)

    assert records[0].text == "CT scan findings text"


def test_tc008_ocr_confidence_logged_at_debug(tmp_path, caplog):
    """TC-008: OCR confidence is logged at DEBUG with '[OCR] page=N confidence=X.X' (AC-3)."""
    path = _make_pdf(tmp_path, [""])

    with caplog.at_level(logging.DEBUG, logger="pdf_parser"):
        with patch("pdf_parser._run_ocr", return_value=("text", 80.0)):
            parse_pdf(path)

    assert any("[OCR] page=1 confidence=80.0" in r.message for r in caplog.records)


def test_tc009_low_ocr_confidence_logs_warning(tmp_path, caplog):
    """TC-009: OCR confidence below 30 logs an additional WARNING (edge case)."""
    path = _make_pdf(tmp_path, [""])

    with caplog.at_level(logging.WARNING, logger="pdf_parser"):
        with patch("pdf_parser._run_ocr", return_value=("poor quality text", 15.0)):
            parse_pdf(path)

    warning_messages = [r.message for r in caplog.records if r.levelno == logging.WARNING]
    assert any("15.0" in msg for msg in warning_messages)


# ---------------------------------------------------------------------------
# parse_pdf — Tesseract not installed
# ---------------------------------------------------------------------------


def test_tc010_tesseract_not_found_logs_error(tmp_path, caplog):
    """TC-010: TesseractNotFoundError causes an ERROR log (edge case)."""
    path = _make_pdf(tmp_path, [""])

    with caplog.at_level(logging.ERROR, logger="pdf_parser"):
        with patch(
            "pdf_parser._run_ocr",
            side_effect=pytesseract.TesseractNotFoundError(),
        ):
            parse_pdf(path)

    assert any("Tesseract not found" in r.message for r in caplog.records)


def test_tc011_tesseract_not_found_adds_empty_record(tmp_path):
    """TC-011: TesseractNotFoundError produces a record with text='' and ocr_used=True."""
    path = _make_pdf(tmp_path, [""])

    with patch(
        "pdf_parser._run_ocr",
        side_effect=pytesseract.TesseractNotFoundError(),
    ):
        records = parse_pdf(path)

    assert len(records) == 1
    assert records[0].text == ""
    assert records[0].ocr_used is True


def test_tc012_tesseract_not_found_continues_next_page(tmp_path):
    """TC-012: TesseractNotFoundError on one page does not stop processing remaining pages."""
    path = _make_pdf(tmp_path, ["", ""])  # two blank pages

    with patch(
        "pdf_parser._run_ocr",
        side_effect=pytesseract.TesseractNotFoundError(),
    ):
        records = parse_pdf(path)

    assert len(records) == 2
    assert records[0].page_num == 1
    assert records[1].page_num == 2


# ---------------------------------------------------------------------------
# parse_pdf — error handling
# ---------------------------------------------------------------------------


def test_tc013_raises_file_not_found_for_missing_pdf(tmp_path):
    """TC-013: parse_pdf raises FileNotFoundError for a non-existent file path."""
    missing = str(tmp_path / "missing.pdf")
    with pytest.raises(FileNotFoundError, match="PDF file not found"):
        parse_pdf(missing)


def test_tc014_fitz_exceptions_propagate_for_corrupt_pdf(tmp_path):
    """TC-014: Exceptions from fitz.open propagate to the caller (AC-5)."""
    dummy = tmp_path / "corrupt.pdf"
    dummy.write_bytes(b"")  # exists so FileNotFoundError check passes

    with patch("pdf_parser.fitz.open", side_effect=RuntimeError("corrupt PDF")):
        with pytest.raises(RuntimeError, match="corrupt PDF"):
            parse_pdf(str(dummy))


def test_tc015_empty_pdf_returns_empty_list(tmp_path):
    """TC-015: A PDF with no pages returns an empty list."""
    path = _make_pdf(tmp_path, [])  # 0-page document

    records = parse_pdf(path)

    assert records == []


# ---------------------------------------------------------------------------
# parse_pdf — mixed content
# ---------------------------------------------------------------------------


def test_tc016_mixed_pdf_correct_ocr_used_flags(tmp_path):
    """TC-016: Mixed PDF has ocr_used=False for text pages and True for blank pages (AC-2)."""
    # Page 1: text (above threshold) — no OCR
    # Page 2: blank — OCR triggered
    path = _make_pdf(tmp_path, ["Sufficient text content for direct extraction.", ""])

    with patch("pdf_parser._run_ocr", return_value=("scanned text", 70.0)):
        records = parse_pdf(path)

    assert len(records) == 2
    assert records[0].ocr_used is False
    assert records[1].ocr_used is True
