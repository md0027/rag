"""
fusion.py — Hybrid search engine, RRF fusion, and modality-filter pipeline.

Combines pgvector cosine similarity search with PostgreSQL full-text search
(``ts_rank`` + ``plainto_tsquery`` on the GIN index), merges the ranked
candidate lists using Reciprocal Rank Fusion (RRF), and routes queries through
a user-selected modality filter (text-only, images-only, or both).

Design traceability:
  FR-023  hybrid vector + full-text search with RRF merge
  FR-024  modality filtering (text / images / both)
  FR-025  cross-folder UNION text and image search
  AIR-R03 source-level deduplication and combined re-ranking
"""

import logging
from typing import Any, List, Optional

import numpy as np
import psycopg2
import psycopg2.extensions
from psycopg2 import sql
from pgvector.psycopg2 import register_vector

from pgvector_store import sanitize_folder_name
from text_retriever import search_text
from image_retriever import search_images

logger = logging.getLogger(__name__)

_TEXT_TABLE_SUFFIX: str = "_text_vectors"
_VALID_MODALITIES: frozenset = frozenset({"text", "images", "both"})

# Reciprocal Rank Fusion constant.  Industry default is 60 (Robertson, 2009).
_RRF_K_DEFAULT: int = 60


# ---------------------------------------------------------------------------
# Connection helper
# ---------------------------------------------------------------------------


def _connect(database_url: Optional[str] = None) -> psycopg2.extensions.connection:
    """Open a psycopg2 connection with the pgvector type adapter registered."""
    dsn = database_url
    if dsn is None:
        from config import get_settings  # noqa: PLC0415

        dsn = get_settings().database_url
    conn = psycopg2.connect(dsn)
    register_vector(conn)
    return conn


# ---------------------------------------------------------------------------
# Relevance score helper
# ---------------------------------------------------------------------------


def _get_relevance_score(entry: dict) -> float:
    """Return a higher-is-better relevance score for *entry*.

    Text results produced by :func:`rrf_merge` carry an ``rrf_score`` field
    (higher = more relevant).  Image results carry a ``score`` field that is
    a cosine distance (lower = more similar).  This helper converts both to a
    unified higher-is-better scale so :func:`fuse_modalities` can compare them
    consistently.
    """
    if "rrf_score" in entry:
        return float(entry["rrf_score"])
    # Cosine distance → cosine similarity (0..1, higher is better).
    return 1.0 - float(entry.get("score", 0.5))


# ---------------------------------------------------------------------------
# Candidate identity key
# ---------------------------------------------------------------------------


def _candidate_key(result: dict) -> tuple:
    """Stable identity key for deduplicating the same chunk across ranked lists."""
    return (result.get("source_file", ""), result.get("chunk_text", ""))


# ---------------------------------------------------------------------------
# Private: Full-Text Search leg
# ---------------------------------------------------------------------------


def _fts_search_text(
    query: str,
    folder_names: List[str],
    top_k: int,
    conn: Any,
) -> List[dict]:
    """Execute PostgreSQL FTS against the GIN index on ``chunk_text`` (AC-1).

    Builds a UNION ALL of ``ts_rank … plainto_tsquery`` sub-selects across
    each ``{folder}_text_vectors`` table, ordering by ``ts_rank`` descending.

    Uses ``plainto_tsquery`` so arbitrary user text (including special
    characters and non-ASCII medical terms) is always converted to a valid
    tsquery without raising a syntax error.  Any remaining database-level
    exception is caught and logged; the function returns ``[]`` in that case
    so the caller's RRF step degenerates to vector-only scoring.

    Args:
        query: Raw user query string.
        folder_names: List of folder names whose tables are searched.
        top_k: Maximum rows to return.
        conn: Open psycopg2 connection (not owned — caller manages lifecycle).

    Returns:
        List of dicts with keys: ``chunk_text``, ``source_file``, ``page_num``,
        ``section``, ``folder_name``, ``file_hash``, ``score`` (ts_rank float).
    """
    table_names: List[str] = [
        f"{sanitize_folder_name(fn)}{_TEXT_TABLE_SUFFIX}" for fn in folder_names
    ]

    params: list = []
    subqueries = []
    for tname in table_names:
        tbl = sql.Identifier(tname)
        # Each subquery needs the query string twice: once for ts_rank, once for WHERE.
        subqueries.append(
            sql.SQL(
                "SELECT chunk_text, source_file, page_num, section, folder_name, "
                "file_hash, "
                "ts_rank(to_tsvector('english', chunk_text), "
                "        plainto_tsquery('english', %s)) AS score "
                "FROM {tbl} "
                "WHERE to_tsvector('english', chunk_text) "
                "      @@ plainto_tsquery('english', %s)"
            ).format(tbl=tbl)
        )
        params.extend([query, query])

    union_q = sql.SQL(" UNION ALL ").join(subqueries)
    full_q = sql.SQL(
        "SELECT chunk_text, source_file, page_num, section, "
        "folder_name, file_hash, score "
        "FROM ({inner}) AS _fts_combined "
        "ORDER BY score DESC LIMIT %s"
    ).format(inner=union_q)
    params.append(top_k)

    rows: list = []
    with conn.cursor() as cur:
        try:
            cur.execute(full_q, params)
            rows = cur.fetchall()
        except Exception as exc:
            # Edge case: malformed tsquery or missing GIN index — fall back to [].
            logger.warning(
                "FTS search failed, falling back to empty results: %s", exc
            )
            try:
                conn.rollback()
            except Exception:
                pass
            rows = []

    return [
        {
            "chunk_text": r[0],
            "source_file": r[1],
            "page_num": r[2],
            "section": r[3],
            "folder_name": r[4],
            "file_hash": r[5],
            "score": float(r[6]),
        }
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Public: RRF merge
# ---------------------------------------------------------------------------


def rrf_merge(
    vector_results: List[dict],
    fts_results: List[dict],
    k: int = _RRF_K_DEFAULT,
) -> List[dict]:
    """Merge two ranked candidate lists using Reciprocal Rank Fusion (AC-2).

    RRF score formula::

        rrf_score(d) = 1/(k + rank_vector(d)) + 1/(k + rank_fts(d))

    where ``rank_i(d)`` is the 1-based position of document ``d`` in list ``i``,
    or ``k`` if the document does not appear in that list.

    Args:
        vector_results: Candidates ranked by cosine similarity (most similar first).
        fts_results: Candidates ranked by ``ts_rank`` score (highest first).
        k: RRF smoothing constant.  Default 60.

    Returns:
        Merged list of all unique candidates sorted by descending ``rrf_score``.
        Each dict has an ``rrf_score`` field added.
    """
    vector_ranks: dict = {
        _candidate_key(r): rank for rank, r in enumerate(vector_results, 1)
    }
    fts_ranks: dict = {
        _candidate_key(r): rank for rank, r in enumerate(fts_results, 1)
    }

    # Collect all unique candidates preserving first-seen dict for base fields.
    all_candidates: dict = {}
    for r in vector_results:
        key = _candidate_key(r)
        if key not in all_candidates:
            all_candidates[key] = r
    for r in fts_results:
        key = _candidate_key(r)
        if key not in all_candidates:
            all_candidates[key] = r

    merged: List[dict] = []
    for key, base in all_candidates.items():
        vrank = vector_ranks.get(key, k)
        frank = fts_ranks.get(key, k)
        entry = dict(base)
        entry["rrf_score"] = 1.0 / (k + vrank) + 1.0 / (k + frank)
        merged.append(entry)

    merged.sort(key=lambda x: x["rrf_score"], reverse=True)
    return merged


# ---------------------------------------------------------------------------
# Public: Hybrid text search (vector + FTS → RRF)
# ---------------------------------------------------------------------------


def hybrid_search_text(
    query: str,
    query_vec: np.ndarray,
    folder_names: List[str],
    top_k: int = 5,
    *,
    database_url: Optional[str] = None,
    conn: Optional[Any] = None,
) -> List[dict]:
    """Execute vector + FTS search and return RRF-merged results (AC-1).

    Fetches ``top_k * 3`` candidates from each leg to maximise RRF coverage,
    then returns the top *top_k* results after fusion.

    Args:
        query: Raw text query for the FTS leg.
        query_vec: 384-dimensional ``float32`` embedding for the vector leg.
        folder_names: Folders to search (UNION ALL across tables).
        top_k: Final number of results to return.
        database_url: Optional PostgreSQL DSN; falls back to app settings.
        conn: Optional pre-opened connection.  Caller manages lifecycle.

    Returns:
        Up to *top_k* dicts with ``rrf_score`` populated, sorted descending.
    """
    candidate_k = top_k * 3  # wider pool improves RRF recall

    _owns_conn = conn is None
    if _owns_conn:
        conn = _connect(database_url)

    try:
        vector_results = search_text(
            query_vec,
            folder_names=folder_names,
            top_k=candidate_k,
            conn=conn,
        )
        fts_results = _fts_search_text(query, folder_names, candidate_k, conn)
    finally:
        if _owns_conn:
            conn.close()

    merged = rrf_merge(vector_results, fts_results)
    return merged[:top_k]


# ---------------------------------------------------------------------------
# Public: Modality fusion
# ---------------------------------------------------------------------------


def fuse_modalities(
    text_results: List[dict],
    image_results: List[dict],
) -> List[dict]:
    """Deduplicate and merge text and image results with ``result_type`` tags (AC-3).

    Assigns ``result_type="text"`` to all text entries and ``result_type="image"``
    to all image entries, then deduplicates by ``(source_file, page_num)`` keeping
    the entry with the higher relevance score.

    Relevance comparison uses :func:`_get_relevance_score`, which normalises
    ``rrf_score`` and cosine distance ``score`` to a higher-is-better scale.

    Args:
        text_results: List of text chunk dicts (may include ``rrf_score``).
        image_results: List of image dicts (carry cosine ``score``).

    Returns:
        Deduplicated list sorted by descending relevance.
    """
    combined: List[dict] = []
    for r in text_results:
        entry = dict(r)
        entry["result_type"] = "text"
        combined.append(entry)
    for r in image_results:
        entry = dict(r)
        entry["result_type"] = "image"
        combined.append(entry)

    # Deduplicate by (source_file, page_num) — keep the higher-scoring entry.
    seen: dict = {}
    for entry in combined:
        key = (entry.get("source_file"), entry.get("page_num"))
        if key not in seen or _get_relevance_score(entry) > _get_relevance_score(seen[key]):
            seen[key] = entry

    deduped = list(seen.values())
    deduped.sort(key=_get_relevance_score, reverse=True)
    return deduped


# ---------------------------------------------------------------------------
# Public: Top-level search pipeline
# ---------------------------------------------------------------------------


def search(
    query: str,
    text_query_vec: np.ndarray,
    folder_names: List[str],
    top_k: int = 5,
    modality: str = "both",
    *,
    image_query_vec: Optional[np.ndarray] = None,
    use_hybrid: bool = True,
    database_url: Optional[str] = None,
    conn: Optional[Any] = None,
) -> List[dict]:
    """Top-level search pipeline with modality filtering (AC-4, AC-5, AC-6).

    Routes the query through the appropriate search legs based on *modality*:

    * ``"text"``   — text search only (hybrid or vector); returns with ``result_type="text"``.
    * ``"images"`` — image search only; returns with ``result_type="image"``.
    * ``"both"``   — both legs; fused and deduplicated via :func:`fuse_modalities`.

    Args:
        query: Raw text query string (used by the FTS leg when *use_hybrid* is True).
        text_query_vec: 384-dim query embedding for the text/vector search leg.
        folder_names: Folders to search.
        top_k: Maximum results per leg before fusion.
        modality: One of ``"text"``, ``"images"``, ``"both"`` (default).
        image_query_vec: 512-dim query embedding required when modality is
            ``"images"`` or ``"both"``.
        use_hybrid: If *True* (default), use :func:`hybrid_search_text` (vector+FTS+RRF)
            for the text leg; if *False*, use plain vector search only.
        database_url: Optional PostgreSQL DSN.
        conn: Optional pre-opened connection shared across both legs.

    Returns:
        Ranked result list with ``result_type`` field on every entry.

    Raises:
        ValueError: If *modality* is not one of the valid values.
        ValueError: If *image_query_vec* is ``None`` when images are needed.
    """
    if modality not in _VALID_MODALITIES:
        raise ValueError(
            f"modality must be one of {sorted(_VALID_MODALITIES)}, got {modality!r}"
        )

    if modality in ("images", "both") and image_query_vec is None:
        raise ValueError(
            "image_query_vec is required when modality is 'images' or 'both'."
        )

    text_results: List[dict] = []
    image_results: List[dict] = []

    if modality in ("text", "both"):
        if use_hybrid:
            text_results = hybrid_search_text(
                query,
                text_query_vec,
                folder_names,
                top_k,
                database_url=database_url,
                conn=conn,
            )
        else:
            text_results = search_text(
                text_query_vec,
                folder_names=folder_names,
                top_k=top_k,
                database_url=database_url,
                conn=conn,
            )

    if modality in ("images", "both"):
        image_results = search_images(
            image_query_vec,
            folder_names=folder_names,
            top_k=top_k,
            database_url=database_url,
            conn=conn,
        )

    if modality == "text":
        for r in text_results:
            r["result_type"] = "text"
        return text_results

    if modality == "images":
        for r in image_results:
            r["result_type"] = "image"
        return image_results

    # modality == "both"
    return fuse_modalities(text_results, image_results)
