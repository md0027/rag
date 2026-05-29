"""
pgvector_store.py — Per-folder pgvector table lifecycle management.

Dynamically creates and drops the pair of vector tables used by each registered
folder in the Radiology RAG system (US_005 / EP-DATA-I).

Design traceability:
  DR-001  text vector table schema — vector(384), chunk_text, source_file, …
  DR-002  image vector table schema — vector(512), image_path, source_file, …
  DR-005  SHA-256 hash-based deduplication via compute_file_hash()
  DR-006  per-folder isolation: drop two tables to remove an entire folder index
  DR-007  HNSW indexes on all vector columns (m=16, ef_construction=64, vector_cosine_ops)
  DR-008  GIN indexes using to_tsvector('english', chunk_text) on text vector tables
  DR-010  dynamic DDL at ingestion time — no manual migration needed
  FR-014  dynamic per-folder table creation at ingestion time
  FR-015  upsert text vector records with full metadata
  FR-016  upsert image vector records with full metadata
  FR-017  HNSW index creation with m=16, ef_construction=64, vector_cosine_ops
  FR-018  GIN index creation using to_tsvector on chunk_text
  TR-004  PostgreSQL 16 with pgvector extension ≥ 0.7

Security note: all DDL identifier injection uses psycopg2.sql.Identifier, which
quotes identifiers with double-quotes, preventing SQL injection via folder names
even though sanitize_folder_name() already enforces a strict alphanumeric+_ rule.
"""

import hashlib
import logging
import re
from dataclasses import dataclass
from typing import List, Optional, Sequence

import psycopg2
import psycopg2.extensions
import psycopg2.extras
from psycopg2 import sql
from pgvector.psycopg2 import register_vector

logger = logging.getLogger(__name__)

# Minimum supported pgvector extension version (0.7.0)
_PGVECTOR_MIN_VERSION: tuple[int, ...] = (0, 7, 0)

# PostgreSQL identifier max length is 63 bytes.
# The longest table suffix we generate is "_image_vectors" (14 chars),
# so folder_name must fit within 63 - 14 = 49 characters.
_FOLDER_NAME_MAX_LEN: int = 49

# HNSW tuning parameters (DR-007, FR-017).  Both values are embedded into the
# SQL template string below at module import time via an f-string so the
# constants remain the single source of truth for these numbers.
_HNSW_M: int = 16
_HNSW_EF_CONSTRUCTION: int = 64

# SQL DDL templates for index creation.
# Dynamic parts ({idx}, {tbl}) are replaced by psycopg2.sql.Identifier at
# runtime — all other content is fixed and not user-controlled.
_SQL_HNSW: str = (
    f"CREATE INDEX IF NOT EXISTS {{idx}} ON {{tbl}} "
    f"USING hnsw (embedding vector_cosine_ops) "
    f"WITH (m={_HNSW_M}, ef_construction={_HNSW_EF_CONSTRUCTION});"
)
_SQL_GIN: str = (
    "CREATE INDEX IF NOT EXISTS {idx} ON {tbl} "
    "USING gin (to_tsvector('english', chunk_text));"
)


@dataclass
class TextVectorRecord:
    """A single text chunk ready for storage in the text vectors table (DR-001).

    Attributes:
        embedding: 384-dimensional BioMedBERT embedding as a plain float list.
        chunk_text: The raw text content of the chunk.
        source_file: Path of the source PDF or document file.
        folder_name: Name of the owning folder (raw, will be sanitized at upsert).
        file_hash: SHA-256 hex digest of the source file for deduplication (DR-005).
        page_num: 1-based page number within the source document, or None.
        section: Section heading extracted from the document, or None.
    """

    embedding: List[float]
    chunk_text: str
    source_file: str
    folder_name: str
    file_hash: str
    page_num: Optional[int] = None
    section: Optional[str] = None


@dataclass
class ImageVectorRecord:
    """A single extracted image ready for storage in the image vectors table (DR-002).

    Attributes:
        embedding: 512-dimensional BiomedCLIP embedding as a plain float list.
        image_path: Path of the extracted image file on disk.
        source_file: Path of the source PDF or document file.
        folder_name: Name of the owning folder (raw, will be sanitized at upsert).
        page_num: 1-based page number the image was extracted from, or None.
    """

    embedding: List[float]
    image_path: str
    source_file: str
    folder_name: str
    page_num: Optional[int] = None


class FolderNameError(ValueError):
    """Raised when a folder name cannot be safely converted to a PostgreSQL identifier.

    This is a validation-boundary error — callers should surface the message to the
    user so they can rename the folder before registering it.
    """


def sanitize_folder_name(folder_name: str) -> str:
    """Convert a folder name to a safe PostgreSQL table identifier component.

    Transformation rules (applied in order):
      1. Reject empty or whitespace-only input.
      2. Lowercase the entire string.
      3. Replace every run of characters that are NOT [a-z0-9] with a single ``_``.
      4. Strip leading and trailing underscores from the result.
      5. Reject if the result is now empty (input had no alphanumeric content).
      6. Reject if the result starts with a digit (PostgreSQL prohibits digit-leading
         unquoted identifiers — using sql.Identifier quotes them, but we enforce this
         rule regardless for consistent table-name readability).
      7. Reject if the sanitized name exceeds _FOLDER_NAME_MAX_LEN characters.

    Args:
        folder_name: Raw folder name provided by the user.

    Returns:
        A sanitized ASCII string containing only [a-z0-9_], ≤ 49 characters,
        safe to embed in table names such as ``{result}_text_vectors``.

    Raises:
        FolderNameError: If the name cannot be converted to a valid identifier.
    """
    if not folder_name or not folder_name.strip():
        raise FolderNameError("Folder name must not be empty.")

    # Step 2–3: lowercase and collapse all non-alphanumeric runs to a single underscore
    sanitized = re.sub(r"[^a-z0-9]+", "_", folder_name.lower())

    # Step 4: strip leading/trailing underscores produced by leading/trailing special chars
    sanitized = sanitized.strip("_")

    # Step 5: nothing left after stripping means the input had no usable characters
    if not sanitized:
        raise FolderNameError(
            f"Folder name {folder_name!r} contains no alphanumeric characters. "
            "Use a name that includes at least one letter or digit."
        )

    # Step 6: PostgreSQL identifiers that start with a digit are only valid when quoted;
    # we reject them here to keep table names readable without quoting in SQL clients.
    if sanitized[0].isdigit():
        raise FolderNameError(
            f"Sanitized folder name {sanitized!r} (from {folder_name!r}) starts "
            "with a digit. Rename the folder to start with a letter."
        )

    # Step 7: enforce maximum length so the full table name stays within 63 bytes
    if len(sanitized) > _FOLDER_NAME_MAX_LEN:
        raise FolderNameError(
            f"Sanitized folder name {sanitized!r} is {len(sanitized)} characters "
            f"long, exceeding the {_FOLDER_NAME_MAX_LEN}-character limit. "
            "Use a shorter folder name."
        )

    return sanitized


def compute_file_hash(file_path: str) -> str:
    """Compute the SHA-256 hash of a file for ingestion deduplication (DR-005).

    Reads the file in 64 KB chunks so large DICOM/PDF files are handled without
    loading the entire content into memory.

    Args:
        file_path: Absolute or relative path to the file to hash.

    Returns:
        Lowercase 64-character hex-encoded SHA-256 digest, e.g.
        ``'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'``.

    Raises:
        IOError: If the file cannot be opened or read.  Callers should catch
            this and mark the file status as ``'error'`` in the ingestion state.
    """
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def _parse_pgvector_version(version_str: str) -> tuple[int, ...]:
    """Parse a pgvector version string (e.g. ``'0.7.4'``) into a comparable tuple.

    Args:
        version_str: Version string returned by ``pg_extension.extversion``.

    Returns:
        A tuple of ints, e.g. ``(0, 7, 4)``.

    Raises:
        ValueError: If the string cannot be parsed as a dotted-integer version.
    """
    try:
        parts = [int(p) for p in version_str.split(".")[:3]]
        if not parts:
            raise ValueError("Empty version")
        return tuple(parts)
    except (ValueError, AttributeError) as exc:
        raise ValueError(
            f"Cannot parse pgvector version string: {version_str!r}"
        ) from exc


class PgVectorStore:
    """Manages the per-folder pgvector table lifecycle.

    Provides three public operations:

    * ``verify_pgvector_extension()`` — assert that pgvector ≥ 0.7 is installed.
    * ``ensure_tables(folder_name)`` — CREATE TABLE IF NOT EXISTS for the folder's
      text and image vector tables (idempotent, transactional).
    * ``drop_folder_tables(folder_name)`` — DROP TABLE IF EXISTS for both tables,
      completely removing all data for the folder (DR-006).

    All database operations open a fresh psycopg2 connection, perform their work,
    and close the connection.  This design is intentionally stateless — the class
    holds no open connection so it is safe to instantiate once and call from
    multiple threads (each call gets its own connection).

    Example::

        store = PgVectorStore()
        store.verify_pgvector_extension()
        store.ensure_tables("Chest Xrays (2024)")
        # → creates tables: chest_xrays_2024_text_vectors
        #                    chest_xrays_2024_image_vectors
    """

    def __init__(self, database_url: Optional[str] = None) -> None:
        """Initialise the store with a database connection string.

        Args:
            database_url: PostgreSQL DSN (``postgresql://user:pass@host:port/db``).
                If *None*, the value is read from ``Settings.database_url`` at the
                time of the first connection (lazy config access supports testing).
        """
        self._database_url = database_url

    def _connect(self) -> psycopg2.extensions.connection:
        """Open a new psycopg2 connection with the pgvector type adapter registered.

        The pgvector adapter enables Python ↔ PostgreSQL vector type serialisation.
        Without it, reading vector values from query results raises a DataError.

        Returns:
            A fresh, open psycopg2 connection.  The caller is responsible for
            calling ``conn.close()`` (always via a try/finally block).

        Raises:
            psycopg2.OperationalError: If the database is unreachable.
        """
        dsn = self._database_url
        if dsn is None:
            # Deferred import avoids a circular dependency when the module is
            # imported before the FastAPI application wires up its settings.
            from config import get_settings  # noqa: PLC0415

            dsn = get_settings().database_url

        conn = psycopg2.connect(dsn)
        register_vector(conn)
        return conn

    def verify_pgvector_extension(self) -> None:
        """Verify that the pgvector extension is installed with version ≥ 0.7.0.

        Queries ``pg_extension`` directly rather than using ``SHOW`` or a DDL
        probe so the check is read-only and does not require superuser privileges.

        Raises:
            RuntimeError: If pgvector is not installed, or the installed version
                is below 0.7.0.
            psycopg2.OperationalError: If the database connection fails.
        """
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT extversion FROM pg_extension WHERE extname = 'vector';"
                )
                row = cur.fetchone()

            if row is None:
                raise RuntimeError(
                    "The pgvector extension ('vector') is not installed. "
                    "Ensure init_db.sql has run, or execute "
                    "'CREATE EXTENSION IF NOT EXISTS vector;' manually."
                )

            version_str: str = row[0]
            version = _parse_pgvector_version(version_str)
            min_str = ".".join(str(x) for x in _PGVECTOR_MIN_VERSION)

            if version < _PGVECTOR_MIN_VERSION:
                raise RuntimeError(
                    f"pgvector {version_str} is installed but version "
                    f"{min_str}+ is required. Upgrade the pgvector extension."
                )

            logger.info("pgvector extension verified: version %s", version_str)
        finally:
            conn.close()

    def ensure_tables(self, folder_name: str) -> None:
        """Create the text and image vector tables for *folder_name* if not present.

        Both tables are created inside a single transaction.  If any DDL statement
        fails, the transaction is rolled back so no partial table is left behind.
        Calling this method repeatedly for the same folder is safe — the
        ``IF NOT EXISTS`` clause makes subsequent calls no-ops.

        Table schemas (AC-1):

        ``{safe_name}_text_vectors``::

            id          BIGSERIAL PRIMARY KEY
            embedding   vector(384) NOT NULL
            chunk_text  TEXT        NOT NULL
            source_file TEXT        NOT NULL
            page_num    INT
            section     TEXT
            folder_name TEXT        NOT NULL
            file_hash   TEXT
            created_at  TIMESTAMPTZ DEFAULT NOW()

        ``{safe_name}_image_vectors``::

            id          BIGSERIAL PRIMARY KEY
            embedding   vector(512) NOT NULL
            image_path  TEXT        NOT NULL
            source_file TEXT        NOT NULL
            page_num    INT
            folder_name TEXT        NOT NULL
            created_at  TIMESTAMPTZ DEFAULT NOW()

        Args:
            folder_name: Raw folder name.  Sanitized via ``sanitize_folder_name``
                before use as a table identifier.

        Raises:
            FolderNameError: If *folder_name* cannot be sanitized.
            psycopg2.Error: On any database error (connection rolled back).
        """
        safe_name = sanitize_folder_name(folder_name)
        text_table = f"{safe_name}_text_vectors"
        image_table = f"{safe_name}_image_vectors"

        # sql.Identifier quotes table names with double-quotes, preventing injection
        # even though sanitize_folder_name already restricts the character set.
        text_ident = sql.Identifier(text_table)
        image_ident = sql.Identifier(image_table)

        conn = self._connect()
        try:
            conn.autocommit = False

            with conn.cursor() as cur:
                # Text vector table — DR-001
                cur.execute(
                    sql.SQL(
                        """
                        CREATE TABLE IF NOT EXISTS {tbl} (
                            id          BIGSERIAL PRIMARY KEY,
                            embedding   vector(384) NOT NULL,
                            chunk_text  TEXT        NOT NULL,
                            source_file TEXT        NOT NULL,
                            page_num    INT,
                            section     TEXT,
                            folder_name TEXT        NOT NULL,
                            file_hash   TEXT,
                            created_at  TIMESTAMPTZ DEFAULT NOW()
                        );
                        """
                    ).format(tbl=text_ident)
                )

                # Image vector table — DR-002
                cur.execute(
                    sql.SQL(
                        """
                        CREATE TABLE IF NOT EXISTS {tbl} (
                            id          BIGSERIAL PRIMARY KEY,
                            embedding   vector(512) NOT NULL,
                            image_path  TEXT        NOT NULL,
                            source_file TEXT        NOT NULL,
                            page_num    INT,
                            folder_name TEXT        NOT NULL,
                            created_at  TIMESTAMPTZ DEFAULT NOW()
                        );
                        """
                    ).format(tbl=image_ident)
                )

            conn.commit()
            logger.info(
                "Ensured tables for folder %r: %s, %s",
                folder_name,
                text_table,
                image_table,
            )
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def drop_folder_tables(self, folder_name: str) -> None:
        """Drop both vector tables for *folder_name*, removing all indexed data.

        Uses ``DROP TABLE IF EXISTS`` so the call is safe even when the tables
        were never created (e.g., ingestion failed before table creation).
        Both DROP statements run in a single transaction for atomicity — either
        both tables are dropped or neither is (DR-006).

        Args:
            folder_name: Raw folder name.  Sanitized via ``sanitize_folder_name``
                before use as a table identifier.

        Raises:
            FolderNameError: If *folder_name* cannot be sanitized.
            psycopg2.Error: On any database error (connection rolled back).
        """
        safe_name = sanitize_folder_name(folder_name)
        text_table = f"{safe_name}_text_vectors"
        image_table = f"{safe_name}_image_vectors"

        text_ident = sql.Identifier(text_table)
        image_ident = sql.Identifier(image_table)

        conn = self._connect()
        try:
            conn.autocommit = False

            with conn.cursor() as cur:
                cur.execute(
                    sql.SQL("DROP TABLE IF EXISTS {tbl};").format(tbl=text_ident)
                )
                cur.execute(
                    sql.SQL("DROP TABLE IF EXISTS {tbl};").format(tbl=image_ident)
                )

            conn.commit()
            logger.info(
                "Dropped tables for folder %r: %s, %s",
                folder_name,
                text_table,
                image_table,
            )
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def upsert_text_vectors(
        self,
        folder_name: str,
        source_file: str,
        records: Sequence[TextVectorRecord],
    ) -> int:
        """Replace all text vectors for *source_file* with a new batch (FR-015).

        Both the DELETE of stale records and the INSERT of new records run inside
        a single transaction to guarantee atomicity (AC-5 — all chunks for a file
        succeed or none are stored).

        When a file is ingested for the first time there are no rows to delete;
        the DELETE is a no-op.  When a file changes (different file_hash), the
        old records are deleted before the new embeddings are inserted (AC-4).

        The ``created_at`` column is not included in the INSERT column list; the
        database populates it automatically via ``DEFAULT NOW()``.

        Args:
            folder_name: Raw folder name. Sanitized via ``sanitize_folder_name``
                before use as a table identifier.
            source_file: Path of the source document. Used as the key to identify
                which existing rows to remove before re-inserting.
            records: Sequence of ``TextVectorRecord`` to insert. If empty, the
                method returns ``0`` without opening a database connection.

        Returns:
            Number of records inserted.

        Raises:
            FolderNameError: If *folder_name* cannot be sanitized.
            psycopg2.Error: On any database error (connection rolled back).
        """
        if not records:
            return 0

        safe_name = sanitize_folder_name(folder_name)
        text_table = f"{safe_name}_text_vectors"
        text_ident = sql.Identifier(text_table)

        conn = self._connect()
        try:
            conn.autocommit = False

            with conn.cursor() as cur:
                # Remove stale records for this source file so a re-ingestion
                # with a different hash replaces rather than duplicates them (AC-4).
                cur.execute(
                    sql.SQL(
                        "DELETE FROM {tbl} WHERE source_file = %s AND folder_name = %s;"
                    ).format(tbl=text_ident),
                    (source_file, folder_name),
                )

                rows = [
                    (
                        r.embedding,
                        r.chunk_text,
                        r.source_file,
                        r.page_num,
                        r.section,
                        r.folder_name,
                        r.file_hash,
                    )
                    for r in records
                ]

                # execute_values requires a plain string query; as_string() renders
                # the sql.Composed object using the cursor's connection encoding.
                insert_sql_str = sql.SQL(
                    "INSERT INTO {tbl} "
                    "(embedding, chunk_text, source_file, page_num, section, "
                    "folder_name, file_hash) "
                    "VALUES %s"
                ).format(tbl=text_ident).as_string(cur)

                psycopg2.extras.execute_values(cur, insert_sql_str, rows)

            conn.commit()
            logger.info(
                "Upserted %d text vector(s) for %r in folder %r",
                len(records),
                source_file,
                folder_name,
            )
            return len(records)
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def upsert_image_vectors(
        self,
        folder_name: str,
        source_file: str,
        records: Sequence[ImageVectorRecord],
    ) -> int:
        """Replace all image vectors for *source_file* with a new batch (FR-016).

        Follows the same DELETE + INSERT transactional pattern as
        ``upsert_text_vectors``, applied to the ``{safe_name}_image_vectors``
        table.

        Args:
            folder_name: Raw folder name. Sanitized via ``sanitize_folder_name``
                before use as a table identifier.
            source_file: Path of the source document used as the deletion key.
            records: Sequence of ``ImageVectorRecord`` to insert. If empty, the
                method returns ``0`` without opening a database connection.

        Returns:
            Number of records inserted.

        Raises:
            FolderNameError: If *folder_name* cannot be sanitized.
            psycopg2.Error: On any database error (connection rolled back).
        """
        if not records:
            return 0

        safe_name = sanitize_folder_name(folder_name)
        image_table = f"{safe_name}_image_vectors"
        image_ident = sql.Identifier(image_table)

        conn = self._connect()
        try:
            conn.autocommit = False

            with conn.cursor() as cur:
                cur.execute(
                    sql.SQL(
                        "DELETE FROM {tbl} WHERE source_file = %s AND folder_name = %s;"
                    ).format(tbl=image_ident),
                    (source_file, folder_name),
                )

                rows = [
                    (
                        r.embedding,
                        r.image_path,
                        r.source_file,
                        r.page_num,
                        r.folder_name,
                    )
                    for r in records
                ]

                insert_sql_str = sql.SQL(
                    "INSERT INTO {tbl} "
                    "(embedding, image_path, source_file, page_num, folder_name) "
                    "VALUES %s"
                ).format(tbl=image_ident).as_string(cur)

                psycopg2.extras.execute_values(cur, insert_sql_str, rows)

            conn.commit()
            logger.info(
                "Upserted %d image vector(s) for %r in folder %r",
                len(records),
                source_file,
                folder_name,
            )
            return len(records)
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def create_indexes(self, folder_name: str) -> None:
        """Create HNSW and GIN indexes for a folder's vector tables (FR-017, FR-018).

        Executes three DDL statements inside a single transaction (DR-010):

        1. **HNSW on** ``{safe_name}_text_vectors.embedding`` — approximate
           nearest-neighbour cosine similarity search (DR-007, AC-1).
        2. **HNSW on** ``{safe_name}_image_vectors.embedding`` — same parameters
           applied to the image embedding column (DR-007, AC-2).
        3. **GIN on** ``{safe_name}_text_vectors.chunk_text`` — full-text search
           using ``to_tsvector('english', chunk_text)`` for hybrid retrieval
           (DR-008, AC-3).

        All statements use ``CREATE INDEX IF NOT EXISTS`` so the method is
        idempotent — calling it on a folder whose indexes already exist is a
        no-op (AC-4).  If any statement fails (e.g., mid-way connection drop),
        the whole transaction is rolled back and no partial indexes are left
        behind.

        Index name convention (all ≤ 62 characters when safe_name ≤ 49 chars):

        * ``{safe_name}_text_emb_idx`` — text HNSW
        * ``{safe_name}_img_emb_idx``  — image HNSW
        * ``{safe_name}_text_gin_idx`` — text GIN

        Args:
            folder_name: Raw folder name.  Sanitized via ``sanitize_folder_name``
                before use as an identifier.

        Raises:
            FolderNameError: If *folder_name* cannot be sanitized.
            psycopg2.Error: On any database error (connection rolled back).
        """
        safe_name = sanitize_folder_name(folder_name)
        text_table = f"{safe_name}_text_vectors"
        image_table = f"{safe_name}_image_vectors"

        # Index names: longest suffix is 13 chars → max total 49+13 = 62 ≤ 63
        text_hnsw_idx = f"{safe_name}_text_emb_idx"
        img_hnsw_idx = f"{safe_name}_img_emb_idx"
        text_gin_idx = f"{safe_name}_text_gin_idx"

        conn = self._connect()
        try:
            conn.autocommit = False

            with conn.cursor() as cur:
                # HNSW on text embeddings (AC-1)
                cur.execute(
                    sql.SQL(_SQL_HNSW).format(
                        idx=sql.Identifier(text_hnsw_idx),
                        tbl=sql.Identifier(text_table),
                    )
                )
                # HNSW on image embeddings (AC-2)
                cur.execute(
                    sql.SQL(_SQL_HNSW).format(
                        idx=sql.Identifier(img_hnsw_idx),
                        tbl=sql.Identifier(image_table),
                    )
                )
                # GIN on chunk_text for hybrid full-text search (AC-3)
                cur.execute(
                    sql.SQL(_SQL_GIN).format(
                        idx=sql.Identifier(text_gin_idx),
                        tbl=sql.Identifier(text_table),
                    )
                )

            conn.commit()
            logger.info(
                "Indexes created for folder %r: %s, %s, %s",
                folder_name,
                text_hnsw_idx,
                img_hnsw_idx,
                text_gin_idx,
            )
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
