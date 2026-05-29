"""Tests for backend/folder_scanner.py — FR-001 recursive file discovery."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from folder_scanner import scan_folder  # noqa: E402


# ---------------------------------------------------------------------------
# scan_folder
# ---------------------------------------------------------------------------


def test_tc001_discovers_pdf_docx_txt_files(tmp_path):
    """TC-001: scan_folder returns .pdf, .docx, and .txt files in a flat folder."""
    (tmp_path / "report.pdf").write_bytes(b"PDF")
    (tmp_path / "notes.docx").write_bytes(b"DOCX")
    (tmp_path / "readme.txt").write_text("text", encoding="utf-8")

    result = scan_folder(str(tmp_path))

    assert len(result) == 3
    assert any("report.pdf" in p for p in result)
    assert any("notes.docx" in p for p in result)
    assert any("readme.txt" in p for p in result)


def test_tc002_skips_unsupported_extensions(tmp_path):
    """TC-002: scan_folder silently skips files with unsupported extensions."""
    (tmp_path / "report.pdf").write_bytes(b"PDF")
    (tmp_path / "image.jpg").write_bytes(b"JPEG")
    (tmp_path / "deck.pptx").write_bytes(b"PPTX")
    (tmp_path / "sheet.xlsx").write_bytes(b"XLSX")

    result = scan_folder(str(tmp_path))

    assert len(result) == 1
    assert result[0].endswith("report.pdf")


def test_tc003_discovers_files_in_subdirectories(tmp_path):
    """TC-003: scan_folder recurses into nested sub-subdirectories (AC-1)."""
    sub1 = tmp_path / "sub1" / "sub2"
    sub1.mkdir(parents=True)
    (sub1 / "deep.pdf").write_bytes(b"PDF")
    (tmp_path / "top.txt").write_text("hello", encoding="utf-8")

    result = scan_folder(str(tmp_path))

    assert len(result) == 2
    assert any("deep.pdf" in p for p in result)
    assert any("top.txt" in p for p in result)


def test_tc004_returns_empty_list_for_empty_folder(tmp_path):
    """TC-004: scan_folder returns [] when no supported files are present."""
    result = scan_folder(str(tmp_path))
    assert result == []


def test_tc005_raises_file_not_found_for_missing_path(tmp_path):
    """TC-005: scan_folder raises FileNotFoundError for a non-existent path (AC-6)."""
    missing = str(tmp_path / "nonexistent")
    with pytest.raises(FileNotFoundError, match="does not exist"):
        scan_folder(missing)


def test_tc006_raises_value_error_for_file_path(tmp_path):
    """TC-006: scan_folder raises ValueError when the path is a file, not a dir (AC-6)."""
    file_path = tmp_path / "file.txt"
    file_path.write_text("content", encoding="utf-8")
    with pytest.raises(ValueError, match="not a directory"):
        scan_folder(str(file_path))


def test_tc007_returns_sorted_paths(tmp_path):
    """TC-007: scan_folder returns paths sorted lexicographically."""
    (tmp_path / "c.pdf").write_bytes(b"C")
    (tmp_path / "a.txt").write_text("A", encoding="utf-8")
    (tmp_path / "b.docx").write_bytes(b"B")

    result = scan_folder(str(tmp_path))

    assert result == sorted(result)
