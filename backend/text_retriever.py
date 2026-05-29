"""
text_retriever.py — Semantic text retrieval from per-folder pgvector tables.

Executes cosine similarity queries using the pgvector ``<=>`` operator against the
``{folder}_text_vectors`` tables created by ``pgvector_store.ensure_tables()``.
Supports both single-folder lookup and cross-folder UNION ALL search.

The function returns results ranked by ascending cosine distance (most similar first)
with no minimum threshold — all rows up to ``top_k`` are returned regardless of score
so that the fusion/re-ranking layer can apply its own filtering (AIR-R02).

Design traceability:
  FR-019  per-folder semantic text search using the <=> cosine distance operator
  FR-021  cross-folder UNION ALL text search
  AIR-R02 top-k retrieval with no minimum score threshold
  NFR-003 ≤500ms p95 at 500K vectors (HNSW index from US_008)
  NFR-005 unlimited corpus growth via dynamic per-folder table naming
"""

import logging
from typing import Any, List, Optional

import numpy as np
import psycopg2
import psycopg2.extensions
from psycopg2 import sql
from pgvector.psycopg2 import register_vector

from pgvector_store import sanitize_folder_name

logger = logging.getLogger(__name__)

# Expected embedding dimension for text queries (BioMedBERT, FR-019).
_TEXT_DIM: int = 384

# Suffix appended to the sanitized folder name to form the table name (DR-001).
_TABLE_SUFFIX: str = "_text_vectors"


# ---------------------------------------------------------------------------
# Connection helper
# ---------------------------------------------------------------------------


def _connect(database_url: Optional[str] = None) -> psycopg2.extensions.connection:
    """Open a psycopg2 connection and register the pgvector type adapter.

    Args:
        database_url: PostgreSQL DSN. If *None*, read from ``Settings.database_url``.

    Returns:
        An open psycopg2 connection with the pgvector adapter registered.

    Raises:
        psycopg2.OperationalError: If the database is unreachable.
    """
    dsn = database_url
    if dsn is None:
        from config import get_settings  # noqa: PLC0415 — deferred to avoid circular import

        dsn = get_settings().database_url
    conn = psycopg2.connect(dsn)
    register_vector(conn)
    return conn


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def search_text(
    query_vec: np.ndarray,
    folder_name: Optional[str] = None,
    top_k: int = 5,
    *,
    folder_names: Optional[List[str]] = None,
    database_url: Optional[str] = None,
    conn: Optional[Any] = None,
) -> List[dict]:
    """Return the top-k most semantically similar text chunks for *query_vec* (AC-1, AC-3).

    Accepts either a single folder (``folder_name`` str) or multiple folders
    (``folder_names`` list).  When multiple folders are supplied the query is
    a UNION ALL across all ``{folder}_text_vectors`` tables, and results are
    ranked globally by cosine distance (AC-3).

    No minimum similarity threshold is applied — the caller is responsible for
    any downstream re-ranking or filtering (AC-5, AIR-R02).

    Args:
        query_vec: 384-dimensional ``float32`` query embedding.  Shape ``(384,)``
            or any shape that flattens to 384 elements.
        folder_name: Single folder name.  Mutually exclusive with *folder_names*;
            if both are provided *folder_names* takes precedence.
        top_k: Maximum number of results to return.  Defaults to 5.
        folder_names: List of folder names for cross-folder UNION search (AC-3).
        database_url: PostgreSQL DSN.  If *None*, falls back to app settings.
        conn: Optional pre-opened psycopg2 connection.  When supplied the
            function uses it directly and does **not** close it on return —
            useful for testing and transaction reuse.

    Returns:
        A list of up to *top_k* dicts, each with keys:
        ``chunk_text``, ``source_file``, ``page_num``, ``section``,
        ``folder_name``, ``file_hash``, ``score`` (float, cosine distance).
        Empty list if the table(s) exist but contain no rows.

    Raises:
        ValueError: If neither *folder_name* nor *folder_names* is provided.
        ValueError: If *folder_names* is an empty list.
        ValueError: If *query_vec* does not have exactly 384 dimensions.
        ValueError: If any resolved table does not exist in PostgreSQL.
        psycopg2.Error: On any other database error.
    """
    # ------------------------------------------------------------------ #
    # 1. Resolve folder list                                               #
    # ------------------------------------------------------------------ #
    if folder_names is not None:
        names: List[str] = list(folder_names)
    elif folder_name is not None:
        names = [folder_name]
    else:
        raise ValueError("Provide either folder_name or folder_names.")

    if not names:
        raise ValueError("folder_names must not be empty.")

    # ------------------------------------------------------------------ #
    # 2. Validate query vector dimension                                   #
    # ------------------------------------------------------------------ #
    query_arr = np.asarray(query_vec, dtype=np.float32).ravel()
    if query_arr.shape[0] != _TEXT_DIM:
        raise ValueError(
            f"Query vector dimension mismatch: expected {_TEXT_DIM}, got {query_arr.shape[0]}"
        )

    # ------------------------------------------------------------------ #
    # 3. Sanitize folder names → table names (SQL injection prevention)   #
    # ------------------------------------------------------------------ #
    table_names: List[str] = [
        f"{sanitize_folder_name(fname)}{_TABLE_SUFFIX}" for fname in names
    ]

    # ------------------------------------------------------------------ #
    # 4. Build UNION ALL query                                             #
    # Each subquery scores rows by cosine distance; the outer wrapper     #
    # orders globally and applies LIMIT.                                  #
    # ------------------------------------------------------------------ #
    params: list = []
    subqueries = []
    for tname in table_names:
        subqueries.append(
            sql.SQL(
                "SELECT chunk_text, source_file, page_num, section, "
                "folder_name, file_hash, "
                "(embedding <=> %s::vector) AS score "
                "FROM {tbl}"
            ).format(tbl=sql.Identifier(tname))
        )
        params.append(query_arr.tolist())

    union_q = sql.SQL(" UNION ALL ").join(subqueries)
    full_q = sql.SQL(
        "SELECT chunk_text, source_file, page_num, section, "
        "folder_name, file_hash, score "
        "FROM ({inner}) AS _combined "
        "ORDER BY score ASC LIMIT %s"
    ).format(inner=union_q)
    params.append(top_k)

    # ------------------------------------------------------------------ #
    # 5. Execute                                                           #
    # ------------------------------------------------------------------ #
    _owns_conn = conn is None
    if _owns_conn:
        conn = _connect(database_url)

    try:
        with conn.cursor() as cur:
            # Verify each table exists before executing the UNION (edge case).
            for tname in table_names:
                cur.execute(
                    "SELECT 1 FROM information_schema.tables "
                    "WHERE table_schema = 'public' AND table_name = %s;",
                    (tname,),
                )
                if cur.fetchone() is None:
                    raise ValueError(f"Table {tname} not found")

            try:
                cur.execute(full_q, params)
            except psycopg2.errors.DataError as exc:
                if "different vector dimensions" in str(exc).lower():
                    raise ValueError(
                        f"Query vector dimension mismatch: expected {_TEXT_DIM}, "
                        f"got {query_arr.shape[0]}"
                    ) from exc
                raise

            rows = cur.fetchall()
    finally:
        if _owns_conn:
            conn.close()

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
