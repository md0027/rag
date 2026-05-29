"""
folder_scanner.py — Recursive file discovery for the ingestion pipeline.

Walks a registered folder tree and returns all files whose extension is one of
the supported ingestion formats: ``.pdf``, ``.docx``, ``.txt``.  Files with any
other extension are silently skipped.

Design traceability:
  FR-001  Recursive scan for .pdf, .docx, .txt files
"""

import logging
import os
from pathlib import Path
from typing import List

logger = logging.getLogger(__name__)

# Extensions accepted by the ingestion pipeline (case-insensitive comparison).
_SUPPORTED_EXTENSIONS: frozenset = frozenset({".pdf", ".docx", ".txt"})


def scan_folder(folder_path: str) -> List[str]:
    """Recursively discover all supported files in a registered folder (FR-001).

    Walks the full directory tree rooted at *folder_path* and collects every
    file whose extension (case-insensitive) is ``.pdf``, ``.docx``, or ``.txt``.
    Files with any other extension are silently skipped (AC-2).

    The returned list is sorted lexicographically so that repeated calls on the
    same folder always produce the same order, making the ingestion pipeline
    deterministic.

    Args:
        folder_path: Absolute or relative path to the registered folder to scan.

    Returns:
        Sorted list of file paths for all discovered supported files.  Returns
        an empty list when no supported files are present (AC-2 / edge case —
        empty folder).

    Raises:
        FileNotFoundError: If *folder_path* does not exist on disk (AC-6).
        ValueError: If *folder_path* exists but is not a directory (AC-6).

    Examples::

        paths = scan_folder("/data/radiology/chest_ct")
        # Returns e.g. ['/data/radiology/chest_ct/report.pdf',
        #               '/data/radiology/chest_ct/notes/summary.txt']
    """
    path = Path(folder_path)

    if not path.exists():
        raise FileNotFoundError(
            f"Folder path does not exist: {folder_path!r}"
        )

    if not path.is_dir():
        raise ValueError(
            f"Path is not a directory: {folder_path!r}"
        )

    discovered: List[str] = []
    for root, _dirs, files in os.walk(folder_path):
        for filename in files:
            if Path(filename).suffix.lower() in _SUPPORTED_EXTENSIONS:
                discovered.append(os.path.join(root, filename))

    discovered.sort()
    logger.debug(
        "Discovered %d supported file(s) in %r", len(discovered), folder_path
    )
    return discovered
