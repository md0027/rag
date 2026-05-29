"""Tests for backend/image_extractor.py — FR-003 PDF embedded image extraction."""

import io
import logging
import os
import sys
from unittest.mock import patch

import fitz
import pytest
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from image_extractor import ImageExtractionRecord, extract_images_from_pdf  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _png_bytes(width: int = 100, height: int = 100, color=(200, 100, 50)) -> bytes:
    """Return raw PNG bytes for a solid-colour image of the given dimensions."""
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=color).save(buf, format="PNG")
    return buf.getvalue()


def _make_pdf_with_images(
    tmp_path,
    sizes: list,
    name: str = "test.pdf",
) -> str:
    """Create a single-page PDF with one embedded image per entry in *sizes*.

    Each entry in *sizes* is a ``(width, height)`` tuple.  The images are
    placed in a row across the page with 10 px gaps.
    """
    doc = fitz.open()
    page = doc.new_page(width=800, height=600)
    x_offset = 10
    for w, h in sizes:
        img_data = _png_bytes(w, h)
        rect = fitz.Rect(x_offset, 10, x_offset + w, 10 + h)
        page.insert_image(rect, stream=img_data)
        x_offset += w + 10
    path = str(tmp_path / name)
    doc.save(path)
    doc.close()
    return path


def _make_pdf_multipage(tmp_path, pages_sizes: list, name: str = "multi.pdf") -> str:
    """Create a multi-page PDF.  *pages_sizes* is a list of size lists per page."""
    doc = fitz.open()
    for sizes in pages_sizes:
        page = doc.new_page(width=800, height=600)
        x_offset = 10
        for w, h in sizes:
            img_data = _png_bytes(w, h)
            rect = fitz.Rect(x_offset, 10, x_offset + w, 10 + h)
            page.insert_image(rect, stream=img_data)
            x_offset += w + 10
    path = str(tmp_path / name)
    doc.save(path)
    doc.close()
    return path


# ---------------------------------------------------------------------------
# ImageExtractionRecord
# ---------------------------------------------------------------------------


def test_tc001_image_extraction_record_stores_attributes():
    """TC-001: ImageExtractionRecord correctly stores all four fields."""
    rec = ImageExtractionRecord(
        image_path="/out/r1/scan_page1_img1.png",
        source_file="/data/scan.pdf",
        page_num=1,
        folder_name="radiology",
    )
    assert rec.image_path == "/out/r1/scan_page1_img1.png"
    assert rec.source_file == "/data/scan.pdf"
    assert rec.page_num == 1
    assert rec.folder_name == "radiology"


# ---------------------------------------------------------------------------
# extract_images_from_pdf — happy paths
# ---------------------------------------------------------------------------


def test_tc002_extracts_single_image_and_saves_png(tmp_path):
    """TC-002: A PDF with one embedded image produces one PNG file on disk (AC-1)."""
    pdf_path = _make_pdf_with_images(tmp_path, [(100, 100)])

    records = extract_images_from_pdf(pdf_path, "radiology", base_dir=str(tmp_path))

    assert len(records) == 1
    assert os.path.isfile(records[0].image_path)


def test_tc003_saved_png_path_follows_naming_convention(tmp_path):
    """TC-003: Saved path includes _page1_img1.png suffix (AC-2)."""
    pdf_path = _make_pdf_with_images(tmp_path, [(100, 100)])

    records = extract_images_from_pdf(pdf_path, "radiology", base_dir=str(tmp_path))

    basename = os.path.basename(records[0].image_path)
    assert "_page1_img1.png" in basename


def test_tc004_returns_record_with_correct_metadata(tmp_path):
    """TC-004: Returned ImageExtractionRecord contains correct metadata (AC-5)."""
    pdf_path = _make_pdf_with_images(tmp_path, [(100, 100)])

    records = extract_images_from_pdf(pdf_path, "radiology", base_dir=str(tmp_path))

    rec = records[0]
    assert rec.source_file == pdf_path
    assert rec.page_num == 1
    assert rec.folder_name == "radiology"
    assert rec.image_path.endswith(".png")


def test_tc005_auto_creates_output_directory(tmp_path):
    """TC-005: Output directory is created automatically if absent (AC-3)."""
    pdf_path = _make_pdf_with_images(tmp_path, [(100, 100)])
    out_root = tmp_path / "images_out"
    # Directory does not exist yet
    assert not out_root.exists()

    extract_images_from_pdf(pdf_path, "radiology", base_dir=str(out_root))

    assert (out_root / "radiology").is_dir()


def test_tc006_multiple_images_same_page_get_sequential_idx(tmp_path):
    """TC-006: Two images on the same page are named _img1 and _img2 (AC-2)."""
    pdf_path = _make_pdf_with_images(tmp_path, [(100, 100), (100, 100)])

    records = extract_images_from_pdf(pdf_path, "radiology", base_dir=str(tmp_path))

    assert len(records) == 2
    basenames = [os.path.basename(r.image_path) for r in records]
    assert any("_img1.png" in b for b in basenames)
    assert any("_img2.png" in b for b in basenames)


def test_tc007_multipage_pdf_collects_all_images(tmp_path):
    """TC-007: Images from all pages are collected into the returned list (AC-5)."""
    pdf_path = _make_pdf_multipage(
        tmp_path, pages_sizes=[[(100, 100)], [(100, 100)]]
    )

    records = extract_images_from_pdf(pdf_path, "radiology", base_dir=str(tmp_path))

    assert len(records) == 2
    assert records[0].page_num == 1
    assert records[1].page_num == 2


# ---------------------------------------------------------------------------
# extract_images_from_pdf — empty / no-image pages
# ---------------------------------------------------------------------------


def test_tc008_page_with_no_images_returns_empty_list(tmp_path):
    """TC-008: A text-only PDF page produces no extraction records (AC-4)."""
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "No images here.", fontsize=12)
    pdf_path = str(tmp_path / "text_only.pdf")
    doc.save(pdf_path)
    doc.close()

    records = extract_images_from_pdf(pdf_path, "radiology", base_dir=str(tmp_path))

    assert records == []


def test_tc009_empty_pdf_returns_empty_list(tmp_path):
    """TC-009: A PDF with zero pages returns an empty list (edge case)."""
    doc = fitz.open()
    pdf_path = str(tmp_path / "empty.pdf")
    doc.save(pdf_path)
    doc.close()

    records = extract_images_from_pdf(pdf_path, "radiology", base_dir=str(tmp_path))

    assert records == []


# ---------------------------------------------------------------------------
# extract_images_from_pdf — small image filtering
# ---------------------------------------------------------------------------


def test_tc010_small_images_below_threshold_are_skipped(tmp_path):
    """TC-010: Images with shortest edge < 32 px are skipped (edge case)."""
    pdf_path = _make_pdf_with_images(tmp_path, [(20, 20)])

    records = extract_images_from_pdf(pdf_path, "radiology", base_dir=str(tmp_path))

    assert records == []
    # No PNG files written in the output directory
    out_dir = tmp_path / "radiology"
    assert not out_dir.exists() or list(out_dir.iterdir()) == []


def test_tc011_images_at_threshold_are_kept(tmp_path):
    """TC-011: A 32×32 image (min=32 on shortest edge) is not skipped (edge case)."""
    pdf_path = _make_pdf_with_images(tmp_path, [(32, 32)])

    records = extract_images_from_pdf(
        pdf_path, "radiology", base_dir=str(tmp_path), min_dimension=32
    )

    assert len(records) == 1


# ---------------------------------------------------------------------------
# extract_images_from_pdf — error handling
# ---------------------------------------------------------------------------


def test_tc012_oserror_on_save_logs_warning_and_continues(tmp_path, caplog):
    """TC-012: OSError on first save is warned and loop continues with the next image."""
    # Two images on one page; first save raises OSError, second succeeds.
    pdf_path = _make_pdf_with_images(tmp_path, [(100, 100), (100, 100)])

    import image_store as _is

    original_save = _is.save_extracted_image
    call_count = [0]

    def _patched_save(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            raise OSError("disk full")
        return original_save(*args, **kwargs)

    with caplog.at_level(logging.WARNING, logger="image_extractor"):
        with patch(
            "image_extractor.image_store.save_extracted_image",
            side_effect=_patched_save,
        ):
            records = extract_images_from_pdf(
                pdf_path, "radiology", base_dir=str(tmp_path)
            )

    assert len(records) == 1
    assert any("Failed to save" in r.message for r in caplog.records)


def test_tc013_raises_file_not_found_for_missing_pdf(tmp_path):
    """TC-013: extract_images_from_pdf raises FileNotFoundError for missing path."""
    with pytest.raises(FileNotFoundError, match="PDF file not found"):
        extract_images_from_pdf(
            str(tmp_path / "missing.pdf"), "radiology", base_dir=str(tmp_path)
        )
