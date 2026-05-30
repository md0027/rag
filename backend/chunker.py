"""
chunker.py — Radiology-aware text chunker: 512-token segments with 50-token overlap.

Splits extracted text into chunks of at most 512 tokens with a 50-token sliding
window overlap, preferring to split at radiology section boundaries and sentence
endings rather than mid-sentence.

Design traceability:
  FR-007   Chunk text into 512-token / 50-token overlap segments at sentence and
           radiology section boundaries
  AIR-R01  RAG pipeline chunking: 512-token segments, 50-token overlap,
           sentence boundaries, radiology section boundaries

Tokenizer notes:
  The default tokenizer is a whitespace word-split suitable for development and
  testing without any model download.  In production the ingestion pipeline
  injects the BioMedBERT tokenizer (sentence-transformers) via the
  ``tokenize_fn`` parameter so that token counts exactly match the embedding
  model used in retrieval (AC-1).
"""

import logging
import re
from dataclasses import dataclass
from typing import Callable, List, Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Default chunk size and overlap in tokens (AC-1, AC-2).
_MAX_TOKENS: int = 512
_OVERLAP_TOKENS: int = 50

# How many tokens before the planned split point to search for a preferred
# boundary (section header or sentence ending).  Widening this increases the
# chance of finding a clean split at the cost of shorter chunks (AC-3, AC-4).
_BOUNDARY_SEARCH_WINDOW: int = 50

# Radiology section headers that act as preferred split boundaries (AC-3).
_SECTION_HEADERS: frozenset = frozenset(
    {"FINDINGS", "IMPRESSION", "TECHNIQUE", "HISTORY", "CONCLUSION"}
)

# Compiled regex for section header detection in chunk text (used by
# _detect_section and _find_section_starts).  Requires a colon (optionally
# preceded by whitespace) after the header keyword so that headers like
# "IMPRESSION:" or "FINDINGS :" are matched but incidental uses of the
# same words as common nouns (e.g., "a good impression") are not (AC-4 edge
# case — mid-paragraph detection without false positives).
_SECTION_PATTERN: re.Pattern = re.compile(
    r"\b(FINDINGS|IMPRESSION|TECHNIQUE|HISTORY|CONCLUSION)\s*:",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class ChunkRecord:
    """A single text chunk produced by the radiology-aware chunker.

    Attributes:
        chunk_index: 0-based position of this chunk within the source text (AC-6).
        text: Chunk text content.  The first ``overlap_tokens`` words are a
            copy of the tail of the preceding chunk, providing cross-boundary
            retrieval context (AC-2).
        token_count: Actual token count of *text* using the tokenizer that was
            applied when generating this chunk (AC-6).
        section: Uppercase radiology section header active in this chunk (e.g.,
            ``"FINDINGS"``), or ``None`` when no header is detected (AC-6).
    """

    chunk_index: int
    text: str
    token_count: int
    section: Optional[str]


# ---------------------------------------------------------------------------
# Internal utilities
# ---------------------------------------------------------------------------


def _default_tokenize(text: str) -> List[str]:
    """Whitespace word-split tokenizer (development / testing default).

    Inject the BioMedBERT tokenizer via ``tokenize_fn`` in production for
    accurate WordPiece token counts that match the embedding model (AC-1).
    """
    return text.split()


def _detect_section(text: str) -> Optional[str]:
    """Return the first radiology section header found in *text*, uppercased.

    Uses case-insensitive matching so ``"findings:"`` and ``"FINDINGS"`` both
    return ``"FINDINGS"`` (edge case).  Returns ``None`` when no header is found.
    """
    match = _SECTION_PATTERN.search(text)
    return match.group(1).upper() if match else None


def _find_sentence_ends(tokens: List[str]) -> set:
    """Return the set of token indices that end a sentence.

    A token is considered a sentence-ending token when it ends with ``.``, ``!``,
    or ``?`` after stripping trailing quote and parenthesis characters.
    """
    return {
        i
        for i, tok in enumerate(tokens)
        if tok.rstrip("\"')").endswith((".", "!", "?"))
    }


def _find_section_starts(tokens: List[str]) -> set:
    """Return the set of token indices that are radiology section header words.

    Strips non-alphabetic characters (e.g., trailing colons) before comparing
    against :data:`_SECTION_HEADERS` so that ``"FINDINGS:"`` and ``"findings"``
    are both recognised (edge case).
    """
    result = set()
    for i, tok in enumerate(tokens):
        clean = re.sub(r"[^A-Za-z]", "", tok)
        if clean.upper() in _SECTION_HEADERS:
            result.add(i)
    return result


# ---------------------------------------------------------------------------
# Main function
# ---------------------------------------------------------------------------


def chunk_text(
    text: str,
    max_tokens: int = _MAX_TOKENS,
    overlap_tokens: int = _OVERLAP_TOKENS,
    tokenize_fn: Optional[Callable[[str], List[str]]] = None,
) -> List[ChunkRecord]:
    """Split text into max_tokens-sized chunks with overlap (FR-007, AIR-R01).

    Algorithm:

    1. Tokenize the full text with *tokenize_fn* (default: word-split).
    2. If the total token count is at most *max_tokens*, return a single chunk
       containing the original text (AC-5).
    3. Otherwise apply a sliding window:

       a. Plan the window end at ``start + max_tokens``.
       b. Search backward from the planned end for up to
          ``_BOUNDARY_SEARCH_WINDOW`` tokens looking first for a radiology
          section header (preferred; AC-3), then for a sentence-ending token
          (fallback; AC-4).
       c. If no boundary is found perform a hard split and log a WARNING (edge).
       d. Emit a :class:`ChunkRecord` for tokens ``[start : end]``.
       e. Advance ``start`` to ``end - overlap_tokens`` so that the last
          *overlap_tokens* tokens of the current chunk become the first tokens
          of the next chunk (AC-2).
       f. Stop when the remaining content after the overlap is at most
          *overlap_tokens* tokens — the tail is already covered by the overlap
          of the last emitted chunk.

    Args:
        text: Extracted text to chunk.  May be empty.
        max_tokens: Maximum token count per chunk.  Default 512 (AC-1).
        overlap_tokens: Token count shared between consecutive chunks.
            Default 50 (AC-2).
        tokenize_fn: Callable that maps a string to a list of tokens (strings
            or any comparable objects).  When ``None``, the whitespace word-split
            default is used.  Inject the production BioMedBERT tokenizer here
            for exact WordPiece token counts (AC-1).

    Returns:
        Ordered list of :class:`ChunkRecord` items.  Returns an empty list for
        empty or whitespace-only input (edge case).
    """
    if tokenize_fn is None:
        tokenize_fn = _default_tokenize

    stripped = text.strip()
    if not stripped:
        return []

    tokens = tokenize_fn(stripped)
    n = len(tokens)

    # Short text: return as a single chunk without splitting (AC-5).
    if n <= max_tokens:
        return [
            ChunkRecord(
                chunk_index=0,
                text=stripped,
                token_count=n,
                section=_detect_section(stripped),
            )
        ]

    sentence_ends = _find_sentence_ends(tokens)
    section_starts = _find_section_starts(tokens)

    chunks: List[ChunkRecord] = []
    chunk_index = 0
    start = 0

    while start < n:
        end = min(start + max_tokens, n)
        hard_split = False

        if end < n:
            # Search backward from the planned end for a preferred boundary.
            search_from = end - 1
            search_to = max(start + overlap_tokens + 1, end - _BOUNDARY_SEARCH_WINDOW)
            best = end

            # Prefer: split immediately before a section header (AC-3).
            for idx in range(search_from, search_to - 1, -1):
                if idx in section_starts:
                    best = idx
                    break

            # Fallback: split immediately after a sentence-ending token (AC-4).
            if best == end:
                for idx in range(search_from, search_to - 1, -1):
                    if idx in sentence_ends:
                        best = idx + 1  # include the sentence-ending token
                        break

            if best == end:
                # No boundary found in the search window — hard split.
                hard_split = True
            else:
                end = best

        chunk_tokens = tokens[start:end]

        if hard_split:
            logger.warning(
                "No sentence or section boundary found; hard split applied "
                "at chunk %d (%d tokens).",
                chunk_index,
                len(chunk_tokens),
            )

        chunk_text_str = " ".join(str(t) for t in chunk_tokens)

        if chunk_text_str.strip():
            chunks.append(
                ChunkRecord(
                    chunk_index=chunk_index,
                    text=chunk_text_str.strip(),
                    token_count=len(chunk_tokens),
                    section=_detect_section(chunk_text_str),
                )
            )
            chunk_index += 1

        # Slide forward: the next window begins with `overlap_tokens` tokens of
        # shared context from the tail of the current window (AC-2).
        next_start = end - overlap_tokens
        if next_start <= start:
            # Safety guard: always advance by at least one token.
            next_start = start + max(1, max_tokens - overlap_tokens)

        # Stop when the remaining content after the overlap is fully covered
        # by the overlap of the chunk just emitted.
        if n - next_start <= overlap_tokens:
            break

        start = next_start

    return chunks
