"""
image_store.py — Local PNG storage lifecycle for extracted medical images.

Provides deterministic path derivation and file-system I/O for PNG images
extracted from ingested PDF documents (DR-009).  Images are stored under:

    data/extracted_images/{folder_name}/{sanitised_stem}_page{page_num}.png

Per-folder subdirectories provide natural isolation — a folder's images can be
deleted independently of all other folders and the pgvector database.

Design traceability:
  DR-009  PNG storage at data/extracted_images/{folder_name}/ with
          source-file and page-number-derived filenames

All functions are stateless utilities; no class is needed.  The only external
I/O is standard POSIX file-system operations — no additional dependencies
beyond Python stdlib are required.
"""

import logging
import os
import re
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)

# Default base directory — matches the startup hook in main.py which pre-creates
# data/extracted_images/ on application start.
_DEFAULT_BASE_DIR: str = "data/extracted_images"


def sanitise_filename_component(text: str) -> str:
    """Convert arbitrary text to a filesystem-safe filename component.

    Transformation rules (applied in order):

    1. Replace every character that is *not* ASCII alphanumeric with ``_``.
    2. Collapse consecutive ``_`` into a single ``_``.
    3. Strip leading and trailing ``_``.
    4. Return ``'unknown'`` if the result is empty (all-symbol input).

    Args:
        text: Any string — e.g., a filename stem or folder name.

    Returns:
        A non-empty, filesystem-safe string containing only ``[a-zA-Z0-9_]``.

    Examples::

        sanitise_filename_component("CT Scan (2024)") == "CT_Scan_2024"
        sanitise_filename_component("report.v2")      == "report_v2"
        sanitise_filename_component("???")            == "unknown"
    """
    sanitised = re.sub(r"[^a-zA-Z0-9]", "_", text)
    sanitised = re.sub(r"_+", "_", sanitised)
    sanitised = sanitised.strip("_")
    return sanitised or "unknown"


def derive_image_filename(
    source_file: str,
    page_num: int,
    img_idx: int = 0,
) -> str:
    """Derive the PNG filename for one extracted image (AC-3).

    Naming convention:

    * Single image per page (``img_idx=0``):
      ``{sanitised_stem}_page{page_num}.png``
    * Multiple images on the same page (``img_idx > 0``):
      ``{sanitised_stem}_page{page_num}_img{img_idx}.png``

    The sanitised stem is derived from ``Path(source_file).stem`` so different
    directory paths that share a filename stem produce the same base name.
    Collision detection during saving logs a warning (see
    :func:`save_extracted_image`).

    Args:
        source_file: Absolute or relative path to the source document.
        page_num: 1-based page number from which the image was extracted.
        img_idx: 0-based index for when multiple images appear on the same page.
            Pass ``0`` (default) for the first (or only) image on a page.

    Returns:
        A filesystem-safe PNG filename string.
    """
    stem = sanitise_filename_component(Path(source_file).stem)
    if img_idx == 0:
        return f"{stem}_page{page_num}.png"
    return f"{stem}_page{page_num}_img{img_idx}.png"


def derive_image_path(
    folder_name: str,
    source_file: str,
    page_num: int,
    img_idx: int = 0,
    base_dir: str = _DEFAULT_BASE_DIR,
) -> str:
    """Derive the full output path for an extracted image (AC-1, AC-3).

    Constructs:
        ``{base_dir}/{sanitised_folder_name}/{derive_image_filename(...)}``

    Both the folder name and the source filename stem are sanitised so that
    paths containing spaces, parentheses, or other special characters are
    mapped to safe subdirectory and file names.

    Args:
        folder_name: Human-readable name of the owning folder.
        source_file: Absolute or relative path to the source document.
        page_num: 1-based page number from which the image was extracted.
        img_idx: 0-based image index for multi-image pages (default ``0``).
        base_dir: Root directory for all extracted images.  Override in tests.

    Returns:
        A full, OS-native path string (not guaranteed to exist on disk).
    """
    sanitised_folder = sanitise_filename_component(folder_name)
    filename = derive_image_filename(source_file, page_num, img_idx)
    return os.path.join(base_dir, sanitised_folder, filename)


def save_extracted_image(
    image_bytes: bytes,
    folder_name: str,
    source_file: str,
    page_num: int,
    img_idx: int = 0,
    base_dir: str = _DEFAULT_BASE_DIR,
) -> str:
    """Save extracted image bytes to disk, auto-creating the directory (AC-1, AC-2).

    Steps:

    1. Derive the output path via :func:`derive_image_path`.
    2. Create the parent directory with ``os.makedirs(..., exist_ok=True)`` if
       it does not yet exist (AC-2 — no manual pre-creation required).
    3. Log a :data:`logging.WARNING` if a file already exists at the target
       path — this indicates a possible stem collision between two source
       files that share the same filename stem in the same folder.
    4. Write *image_bytes* to the file in binary mode.
    5. Return the path of the saved file so callers can store it in the
       :class:`~pgvector_store.ImageVectorRecord`.

    Args:
        image_bytes: Raw PNG bytes to write.
        folder_name: Human-readable name of the owning folder.
        source_file: Absolute or relative path to the source document.
        page_num: 1-based page number from which the image was extracted.
        img_idx: 0-based image index for multi-image pages (default ``0``).
        base_dir: Root directory for all extracted images.  Override in tests.

    Returns:
        The full path where the image was saved.

    Raises:
        OSError: If the directory cannot be created or the file cannot be
            written (e.g., disk full).  The caller should catch this, mark
            the source file as ``'error'`` in the ingestion state, and
            continue with the next file.
    """
    out_path = derive_image_path(folder_name, source_file, page_num, img_idx, base_dir)
    out_dir = os.path.dirname(out_path)
    os.makedirs(out_dir, exist_ok=True)

    if os.path.exists(out_path):
        logger.warning(
            "Image file already exists at %r — possible filename stem collision "
            "between different source files in folder %r.  Overwriting.",
            out_path,
            folder_name,
        )

    with open(out_path, "wb") as fh:
        fh.write(image_bytes)

    logger.debug("Saved extracted image: %r", out_path)
    return out_path


def delete_folder_images(
    folder_name: str,
    base_dir: str = _DEFAULT_BASE_DIR,
) -> None:
    """Delete all extracted images for a folder by removing its subdirectory (AC-4).

    Removes the entire ``{base_dir}/{sanitised_folder_name}/`` directory tree.
    This operation is independent of the pgvector tables and the SQLite state
    database — deleting images here does not drop vector indexes or ingestion
    state records.

    Calling this function when the directory does not exist is a no-op (logged
    at DEBUG level).

    Args:
        folder_name: Human-readable name of the folder whose images to delete.
        base_dir: Root directory for all extracted images.  Override in tests.

    Raises:
        OSError: If the directory exists but cannot be deleted (e.g.,
            permission denied).
    """
    sanitised_folder = sanitise_filename_component(folder_name)
    folder_dir = os.path.join(base_dir, sanitised_folder)

    if os.path.isdir(folder_dir):
        shutil.rmtree(folder_dir)
        logger.info("Deleted extracted images directory: %r", folder_dir)
    else:
        logger.debug(
            "No extracted images directory found at %r; nothing to delete.",
            folder_dir,
        )
