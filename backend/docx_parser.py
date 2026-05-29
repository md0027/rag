"""
docx_parser.py — Word document paragraph extraction for the ingestion pipeline.

Parses ``.docx`` files using python-docx, returning each paragraph as a
:class:`ParagraphRecord` that pairs the paragraph text with its 0-based
positional index within the document.  Positional metadata allows downstream
chunking and retrieval to reference the origin of each text segment without
querying the database.

Design traceability:
  FR-005  Word document parsing with python-docx, paragraph text + positional metadata
  TR-008  python-docx for Word document parsing
"""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import List

import docx

logger = logging.getLogger(__name__)


@dataclass
class ParagraphRecord:
    """A single paragraph extracted from a Word document.

    Attributes:
        paragraph_index: 0-based position of this paragraph within the document.
            Used as the positional reference for downstream chunking and
            embedding (FR-005).
        text: Raw paragraph text exactly as returned by python-docx.  May be
            an empty string for blank lines or structural paragraphs.
    """

    paragraph_index: int
    text: str


def parse_docx(file_path: str) -> List[ParagraphRecord]:
    """Extract all paragraphs from a Word document with positional metadata (FR-005).

    Iterates over ``document.paragraphs`` (in document order) and maps each
    paragraph to a :class:`ParagraphRecord`.  All paragraphs are returned,
    including empty ones, so that paragraph indices remain stable and
    consistent with the source document structure.  Callers may filter empty
    paragraphs downstream before chunking.

    Args:
        file_path: Absolute or relative path to the ``.docx`` file.

    Returns:
        List of :class:`ParagraphRecord` items in document order, one per
        paragraph.

    Raises:
        FileNotFoundError: If *file_path* does not exist on disk.
        Exception: Any exception raised by python-docx (e.g.,
            :class:`zipfile.BadZipFile` for password-protected or corrupt
            files) propagates to the caller.  The ingestion pipeline is
            responsible for catching these exceptions, marking the file as
            ``'error'`` in the SQLite state tracker, and continuing with the
            next file.
    """
    if not Path(file_path).exists():
        raise FileNotFoundError(f"DOCX file not found: {file_path!r}")

    document = docx.Document(file_path)
    records = [
        ParagraphRecord(paragraph_index=idx, text=para.text)
        for idx, para in enumerate(document.paragraphs)
    ]

    logger.debug("Extracted %d paragraph(s) from %r", len(records), file_path)
    return records
