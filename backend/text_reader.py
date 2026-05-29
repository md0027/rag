"""
text_reader.py — UTF-8 plain text file reader with encoding error handling.

Reads ``.txt`` files as UTF-8 text, falling back gracefully on encoding errors
so that partial content is always recoverable for the ingestion pipeline.

Design traceability:
  FR-006  Plain text UTF-8 reading with encoding error handling
"""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def read_text_file(file_path: str) -> str:
    """Read a plain text file, handling encoding errors gracefully (FR-006).

    Attempts strict UTF-8 decoding first.  On a :class:`UnicodeDecodeError`,
    re-reads with ``errors='replace'`` so that undecodable bytes are replaced
    with the Unicode replacement character (U+FFFD) rather than raising an
    exception, and logs a :data:`logging.WARNING` to alert operators of the
    encoding issue (AC-5).

    Args:
        file_path: Absolute or relative path to the ``.txt`` file to read.

    Returns:
        Full file content as a string.  Returns an empty string for zero-byte
        files (edge case — empty file produces no chunks downstream).

    Raises:
        FileNotFoundError: If *file_path* does not exist on disk.
        OSError: If the file cannot be opened (e.g., permission denied).

    Examples::

        content = read_text_file("/data/radiology/notes.txt")
        # Returns the full UTF-8 text content of the file.
    """
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"Text file not found: {file_path!r}")

    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        logger.warning(
            "Encoding error reading %r — re-reading with errors='replace'.",
            file_path,
        )
        return path.read_text(encoding="utf-8", errors="replace")
