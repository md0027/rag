"""Tests for backend/image_store.py — DR-009 extracted image file storage."""

import logging
import os
from unittest.mock import patch

import pytest

from image_store import (
    delete_folder_images,
    derive_image_filename,
    derive_image_path,
    sanitise_filename_component,
    save_extracted_image,
)


# ---------------------------------------------------------------------------
# sanitise_filename_component
# ---------------------------------------------------------------------------


def test_tc001_pure_alphanumeric_unchanged():
    """TC-001: Alphanumeric input is returned unchanged."""
    assert sanitise_filename_component("radiologyReport2024") == "radiologyReport2024"


def test_tc002_special_chars_replaced_with_underscore():
    """TC-002: Spaces, parentheses, and other specials become underscores."""
    result = sanitise_filename_component("CT Scan (2024)")
    assert result == "CT_Scan_2024"


def test_tc003_consecutive_specials_collapsed():
    """TC-003: Runs of special characters collapse to a single underscore."""
    result = sanitise_filename_component("report---v2...final")
    assert result == "report_v2_final"


def test_tc004_leading_trailing_underscores_stripped():
    """TC-004: Leading and trailing underscores are stripped from the result."""
    assert sanitise_filename_component("__report__") == "report"


def test_tc005_all_symbol_input_returns_unknown():
    """TC-005: All-symbol input yields the fallback value 'unknown'."""
    assert sanitise_filename_component("???") == "unknown"


# ---------------------------------------------------------------------------
# derive_image_filename
# ---------------------------------------------------------------------------


def test_tc006_base_pattern_no_img_idx():
    """TC-006: img_idx=0 produces {stem}_page{page_num}.png (AC-3)."""
    result = derive_image_filename("/scans/report.pdf", page_num=5, img_idx=0)
    assert result == "report_page5.png"


def test_tc007_multi_image_suffix_for_idx_gt_zero():
    """TC-007: img_idx > 0 appends _img{idx} before the extension."""
    result = derive_image_filename("/scans/report.pdf", page_num=3, img_idx=2)
    assert result == "report_page3_img2.png"


def test_tc008_sanitises_source_file_stem():
    """TC-008: Special characters in the source filename stem are sanitised."""
    result = derive_image_filename("/data/CT Scan (2024).pdf", page_num=1)
    assert result == "CT_Scan_2024_page1.png"


# ---------------------------------------------------------------------------
# derive_image_path
# ---------------------------------------------------------------------------


def test_tc009_full_path_structure():
    """TC-009: derive_image_path assembles base_dir/folder/filename (AC-1)."""
    expected = os.path.join("/out", "radiology", "report_page2.png")
    result = derive_image_path(
        "radiology", "report.pdf", page_num=2, base_dir="/out"
    )
    assert result == expected


def test_tc010_sanitises_folder_name_in_path():
    """TC-010: Special characters in folder_name are sanitised for the directory."""
    expected = os.path.join("/out", "Chest_X_Ray", "scan_page1.png")
    result = derive_image_path(
        "Chest X-Ray", "scan.pdf", page_num=1, base_dir="/out"
    )
    assert result == expected


# ---------------------------------------------------------------------------
# save_extracted_image
# ---------------------------------------------------------------------------


def test_tc011_creates_file_at_derived_path(tmp_path):
    """TC-011: save_extracted_image writes bytes to the derived path (AC-1)."""
    data = b"\x89PNG\r\nfakeimage"
    saved = save_extracted_image(
        data, "radiology", "report.pdf", page_num=1, base_dir=str(tmp_path)
    )
    assert os.path.isfile(saved)
    with open(saved, "rb") as fh:
        assert fh.read() == data


def test_tc012_auto_creates_directory(tmp_path):
    """TC-012: Target directory is created automatically if absent (AC-2)."""
    folder_dir = tmp_path / "new_folder"
    assert not folder_dir.exists()

    save_extracted_image(
        b"PNG", "new_folder", "scan.pdf", page_num=2, base_dir=str(tmp_path)
    )

    assert folder_dir.is_dir()


def test_tc013_returns_correct_path_string(tmp_path):
    """TC-013: Return value matches derive_image_path for the same arguments (AC-3)."""
    returned = save_extracted_image(
        b"PNG", "radiology", "ct.pdf", page_num=4, img_idx=1, base_dir=str(tmp_path)
    )
    expected = derive_image_path(
        "radiology", "ct.pdf", page_num=4, img_idx=1, base_dir=str(tmp_path)
    )
    assert returned == expected


def test_tc014_warns_on_existing_file(tmp_path, caplog):
    """TC-014: A second write to the same path emits a WARNING log."""
    kwargs = {
        "image_bytes": b"first",
        "folder_name": "radiology",
        "source_file": "report.pdf",
        "page_num": 1,
        "base_dir": str(tmp_path),
    }

    save_extracted_image(**kwargs)  # first write — no warning

    with caplog.at_level(logging.WARNING, logger="image_store"):
        save_extracted_image(**{**kwargs, "image_bytes": b"second"})

    assert any("already exists" in record.message for record in caplog.records)


def test_tc015_oserror_propagates_on_write_failure(tmp_path):
    """TC-015: OSError raised during file write propagates to the caller."""
    folder_dir = tmp_path / "radiology"
    folder_dir.mkdir(parents=True, exist_ok=True)

    with patch("builtins.open", side_effect=OSError("disk full")):
        with pytest.raises(OSError, match="disk full"):
            save_extracted_image(
                b"PNG", "radiology", "report.pdf", page_num=1, base_dir=str(tmp_path)
            )


# ---------------------------------------------------------------------------
# delete_folder_images
# ---------------------------------------------------------------------------


def test_tc016_removes_directory_and_contents(tmp_path):
    """TC-016: delete_folder_images removes the folder subdirectory (AC-4)."""
    save_extracted_image(
        b"PNG", "radiology", "scan.pdf", page_num=1, base_dir=str(tmp_path)
    )
    folder_dir = tmp_path / "radiology"
    assert folder_dir.is_dir()

    delete_folder_images("radiology", base_dir=str(tmp_path))

    assert not folder_dir.exists()


def test_tc017_noop_when_directory_absent(tmp_path):
    """TC-017: delete_folder_images does not raise when directory does not exist."""
    delete_folder_images("nonexistent_folder", base_dir=str(tmp_path))
    # No exception == pass
