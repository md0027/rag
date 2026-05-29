"""
pdf_parser.py — PDF page text extraction with Tesseract OCR fallback.

Processes each PDF page individually using PyMuPDF (fitz) for selectable text
extraction, falling back to Tesseract OCR via pytesseract for pages that
contain no extractable text (scanned or image-only pages).

Per-page processing with ``with fitz.open(...) as doc`` keeps memory bounded
regardless of PDF length, satisfying the hundreds-of-pages edge case.

Design traceability:
  FR-002  PDF per-page text extraction via PyMuPDF with 1-based page number metadata
  FR-004  Scanned page detection and Tesseract OCR with confidence score logging
  TR-008  PyMuPDF (fitz) for PDF text extraction; pytesseract for OCR
"""

import io
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import List

import fitz  # PyMuPDF
import pytesseract
from PIL import Image

logger = logging.getLogger(__name__)

# Pages whose stripped text length is below this character count are treated
# as scanned/image-only and forwarded to the OCR fallback (AC-2).
_OCR_TEXT_THRESHOLD: int = 10

# OCR mean-confidence below this percentage triggers a WARNING log to alert
# operators that extracted text quality may be unreliable (edge case).
_OCR_LOW_CONFIDENCE_THRESHOLD: float = 30.0

# Render zoom factor applied when converting a fitz page to a PIL Image for
# OCR.  2.0× yields ~144 DPI, providing acceptable accuracy while keeping
# per-page memory bounded (edge case: hundreds of pages).
_OCR_RENDER_SCALE: float = 2.0


@dataclass
class PageRecord:
    """Text extracted from a single PDF page.

    Attributes:
        page_num: 1-based page number within the source PDF document (AC-1, AC-4).
        text: Extracted text content.  May be an empty string when OCR yields
            no output (e.g., a blank scanned page).
        ocr_used: ``True`` when Tesseract OCR was invoked for this page;
            ``False`` when PyMuPDF's native selectable-text extraction was used.
    """

    page_num: int
    text: str
    ocr_used: bool


def _render_page_image(fitz_page) -> Image.Image:
    """Render a fitz page to a PIL Image at :data:`_OCR_RENDER_SCALE` zoom.

    Uses PNG round-trip via ``io.BytesIO`` for format-safe conversion.

    Args:
        fitz_page: An open ``fitz.Page`` object.

    Returns:
        A :class:`PIL.Image.Image` ready to pass to pytesseract.
    """
    mat = fitz.Matrix(_OCR_RENDER_SCALE, _OCR_RENDER_SCALE)
    pix = fitz_page.get_pixmap(matrix=mat)
    return Image.open(io.BytesIO(pix.tobytes("png")))


def _run_ocr(fitz_page, page_num: int) -> tuple:
    """Run Tesseract OCR on a fitz page; return ``(text, mean_confidence)``.

    Uses :func:`pytesseract.image_to_data` to retrieve both word tokens and
    individual confidence scores in a single pass.  Mean confidence is
    computed over valid word tokens (those with ``conf >= 0``).

    Args:
        fitz_page: An open ``fitz.Page`` object for the page to process.
        page_num: 1-based page number (used only in type annotations / callers).

    Returns:
        A ``(text, confidence)`` tuple where *text* is the joined OCR output
        and *confidence* is the mean word confidence in the range [0, 100].
        Returns ``("", 0.0)`` when no text is detected.

    Raises:
        pytesseract.TesseractNotFoundError: If the Tesseract binary is not
            installed.  Caller is responsible for handling this.
    """
    pil_image = _render_page_image(fitz_page)
    data = pytesseract.image_to_data(pil_image, output_type=pytesseract.Output.DICT)

    # Compute mean confidence over detected word tokens; conf=-1 = no-text token.
    valid_confs = [c for c in data["conf"] if c >= 0]
    confidence: float = sum(valid_confs) / len(valid_confs) if valid_confs else 0.0

    # Join non-empty word tokens into a single string.
    text: str = " ".join(w for w in data["text"] if w.strip())

    return text, confidence


def parse_pdf(file_path: str) -> List[PageRecord]:
    """Extract text from every page of a PDF file (FR-002, FR-004).

    For each page, the following decision logic is applied:

    1. PyMuPDF extracts native selectable text via ``page.get_text()``.
    2. If the stripped text length is at least :data:`_OCR_TEXT_THRESHOLD`
       characters, it is used directly with ``ocr_used=False`` (AC-2).
    3. Otherwise the page is treated as scanned: :func:`_run_ocr` is invoked,
       ``ocr_used=True`` is set, and the OCR confidence is logged at DEBUG in
       the format ``[OCR] page=N confidence=X.X`` (AC-3).
    4. If confidence is below :data:`_OCR_LOW_CONFIDENCE_THRESHOLD`, an
       additional WARNING is logged to alert the operator (edge case).
    5. If Tesseract is not installed, :class:`pytesseract.TesseractNotFoundError`
       is caught, an ERROR is logged, and a record with ``text=""`` is appended
       so that processing continues for all remaining pages (edge case).

    Args:
        file_path: Absolute or relative path to the ``.pdf`` file.

    Returns:
        List of :class:`PageRecord` items in 1-based page order.  Returns an
        empty list for a PDF with no pages.

    Raises:
        FileNotFoundError: If *file_path* does not exist on disk.
        Exception: Any exception raised by ``fitz.open()`` (e.g.,
            :class:`RuntimeError` for a corrupt or unrecognised file) propagates
            to the caller.  The ingestion pipeline is responsible for catching
            these, marking the file as ``'error'`` in the SQLite state tracker,
            and continuing with the next file (AC-5).
    """
    if not Path(file_path).exists():
        raise FileNotFoundError(f"PDF file not found: {file_path!r}")

    records: List[PageRecord] = []

    with fitz.open(file_path) as doc:
        for idx in range(doc.page_count):
            page = doc[idx]
            page_num: int = idx + 1  # 1-based (AC-1)
            raw_text: str = page.get_text()

            if len(raw_text.strip()) >= _OCR_TEXT_THRESHOLD:
                # Selectable text is sufficient — OCR not triggered (AC-2).
                records.append(
                    PageRecord(page_num=page_num, text=raw_text, ocr_used=False)
                )
                continue

            # --- OCR fallback (AC-3) ---
            try:
                ocr_text, confidence = _run_ocr(page, page_num)
                logger.debug("[OCR] page=%d confidence=%.1f", page_num, confidence)
                if confidence < _OCR_LOW_CONFIDENCE_THRESHOLD:
                    logger.warning(
                        "[OCR] page=%d confidence=%.1f"
                        " — low confidence, text quality may be poor",
                        page_num,
                        confidence,
                    )
                records.append(
                    PageRecord(page_num=page_num, text=ocr_text, ocr_used=True)
                )
            except pytesseract.TesseractNotFoundError:
                logger.error(
                    "[OCR] page=%d Tesseract not found"
                    " — cannot perform OCR on scanned page.",
                    page_num,
                )
                records.append(PageRecord(page_num=page_num, text="", ocr_used=True))

    logger.debug("Parsed %d page(s) from %r", len(records), file_path)
    return records
