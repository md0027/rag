"""
image_extractor.py — Extract embedded images from PDF pages and save as PNG.

Iterates every page of a PDF document using PyMuPDF (fitz), extracts each
embedded image, converts it to PNG format (ensuring consistent output regardless
of the original embedded format), and delegates persistence to
:mod:`image_store`.  Returns structured metadata records ready for handoff to
the embedding pipeline.

Design traceability:
  FR-003  Extract embedded images from PDF pages via PyMuPDF, save as PNG to
          data/extracted_images/{folder_name}/
  TR-008  PyMuPDF (fitz) for PDF image extraction

Dependencies:
  image_store  US_009 — provides save_extracted_image, sanitise_filename_component,
               and the default base directory constant.
"""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import List

import fitz  # PyMuPDF

import image_store

logger = logging.getLogger(__name__)

# Images whose shortest edge is strictly below this pixel count are treated as
# icons, watermarks, or decorative elements and are skipped without logging a
# warning (edge case — avoid embedding non-informative tiny images).
_MIN_IMAGE_DIMENSION: int = 32


@dataclass
class ImageExtractionRecord:
    """Metadata for a single PNG file saved during PDF image extraction.

    Attributes:
        image_path: Absolute or relative path to the saved PNG file on disk.
        source_file: Path to the source PDF from which this image was extracted.
        page_num: 1-based page number within the source PDF.
        folder_name: Name of the registered ingestion folder that owns this image.
    """

    image_path: str
    source_file: str
    page_num: int
    folder_name: str


def extract_images_from_pdf(
    file_path: str,
    folder_name: str,
    base_dir: str = image_store._DEFAULT_BASE_DIR,
    min_dimension: int = _MIN_IMAGE_DIMENSION,
) -> List[ImageExtractionRecord]:
    """Extract all embedded images from a PDF and save each as a PNG file (FR-003).

    For each page, ``page.get_images(full=True)`` returns a list of embedded
    image descriptors.  Each image is retrieved as a :class:`fitz.Pixmap` —
    this handles all source formats (JPEG, TIFF, JBIG2, etc.) by routing
    through PyMuPDF's internal decoders and converting to an in-memory RGB(A)
    bitmap.  CMYK images are converted to RGB before the PNG encode step to
    ensure Pillow / browser compatibility.

    The ``img_idx`` counter (1-based) increments for every image that passes the
    dimension filter, regardless of whether the subsequent PNG save succeeds.
    This keeps the output filename sequence deterministic based on PDF content
    rather than runtime I/O results.

    Args:
        file_path: Absolute or relative path to the ``.pdf`` file.
        folder_name: Human-readable name of the owning ingestion folder.
            Used as the subdirectory name under *base_dir*.
        base_dir: Root directory for extracted images.  Defaults to
            ``data/extracted_images`` matching the startup hook in ``main.py``.
            Override in tests to use a temporary directory.
        min_dimension: Minimum pixel length on the shortest edge.  Images
            strictly smaller than this in either dimension are silently skipped.
            Defaults to :data:`_MIN_IMAGE_DIMENSION` (32 px).

    Returns:
        List of :class:`ImageExtractionRecord` items, one per successfully saved
        PNG, in page-then-image order.  Returns an empty list when the PDF
        contains no qualifying embedded images (AC-4 / edge case).

    Raises:
        FileNotFoundError: If *file_path* does not exist on disk.
        Exception: Any exception from ``fitz.open()`` (e.g., corrupt PDF)
            propagates to the caller.  The ingestion pipeline marks the file
            as ``'error'`` in the SQLite state tracker and continues.
    """
    if not Path(file_path).exists():
        raise FileNotFoundError(f"PDF file not found: {file_path!r}")

    records: List[ImageExtractionRecord] = []

    with fitz.open(file_path) as doc:
        for page_idx in range(doc.page_count):
            page = doc[page_idx]
            page_num: int = page_idx + 1  # 1-based (AC-2)
            images = page.get_images(full=True)

            # img_idx is 1-based per page and increments for every image that
            # passes the dimension filter (AC-2).
            img_idx: int = 1

            for img_info in images:
                xref: int = img_info[0]
                width: int = img_info[2]
                height: int = img_info[3]

                # Skip images that are too small to be medically relevant.
                if min(width, height) < min_dimension:
                    logger.debug(
                        "Skipping small image xref=%d (%dx%d) on page %d of %r",
                        xref,
                        width,
                        height,
                        page_num,
                        file_path,
                    )
                    continue

                # --- Convert to PNG bytes via fitz.Pixmap ---
                try:
                    pix = fitz.Pixmap(doc, xref)
                    # CMYK (and other non-RGB multi-channel) images must be
                    # converted to RGB before PNG encoding (edge case).
                    if pix.n - pix.alpha > 3:
                        pix = fitz.Pixmap(fitz.csRGB, pix)
                    png_bytes: bytes = pix.tobytes("png")
                except Exception as exc:  # noqa: BLE001
                    logger.warning(
                        "Failed to convert image xref=%d on page %d of %r: %s",
                        xref,
                        page_num,
                        file_path,
                        exc,
                    )
                    img_idx += 1
                    continue

                # --- Persist to disk via image_store ---
                try:
                    saved_path = image_store.save_extracted_image(
                        image_bytes=png_bytes,
                        folder_name=folder_name,
                        source_file=file_path,
                        page_num=page_num,
                        img_idx=img_idx,
                        base_dir=base_dir,
                    )
                    records.append(
                        ImageExtractionRecord(
                            image_path=saved_path,
                            source_file=file_path,
                            page_num=page_num,
                            folder_name=folder_name,
                        )
                    )
                    logger.debug(
                        "Saved image %r (page=%d, img_idx=%d)",
                        saved_path,
                        page_num,
                        img_idx,
                    )
                except OSError as exc:
                    logger.warning(
                        "Failed to save image (xref=%d, page=%d) from %r: %s",
                        xref,
                        page_num,
                        file_path,
                        exc,
                    )

                img_idx += 1

    logger.debug(
        "Extracted %d image(s) from %r into folder %r",
        len(records),
        file_path,
        folder_name,
    )
    return records
