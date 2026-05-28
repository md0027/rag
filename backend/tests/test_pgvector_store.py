"""
test_pgvector_store.py — Unit tests for pgvector_store.py (US_005)
pgvector Dynamic Table Creation & Per-Folder Isolation

All database calls are mocked — no live PostgreSQL connection required.

Covers:
  TC-001  sanitize_folder_name — simple alphanumeric name is returned unchanged
  TC-002  sanitize_folder_name — spaces converted to underscores
  TC-003  sanitize_folder_name — hyphens converted to underscores
  TC-004  sanitize_folder_name — dots converted to underscores
  TC-005  sanitize_folder_name — mixed special characters collapsed to single underscores
  TC-006  sanitize_folder_name — empty string raises FolderNameError
  TC-007  sanitize_folder_name — whitespace-only string raises FolderNameError
  TC-008  sanitize_folder_name — all-symbol string raises FolderNameError
  TC-009  sanitize_folder_name — digit-leading result raises FolderNameError
  TC-010  sanitize_folder_name — name exceeding 49 chars raises FolderNameError
  TC-011  _parse_pgvector_version — valid version string → tuple
  TC-012  _parse_pgvector_version — malformed string raises ValueError
  TC-013  verify_pgvector_extension — version 0.7.4 → no exception
  TC-014  verify_pgvector_extension — extension not installed → RuntimeError
  TC-015  verify_pgvector_extension — version 0.6.0 too old → RuntimeError
  TC-016  ensure_tables — DDL executed twice (text + image), transaction committed
  TC-017  ensure_tables — text table DDL contains all 9 required columns
  TC-018  ensure_tables — image table DDL contains all 7 required columns
  TC-019  ensure_tables — database error triggers rollback and re-raises
  TC-020  drop_folder_tables — DROP executed twice, transaction committed
  TC-021  drop_folder_tables — database error triggers rollback and re-raises
  EC-001  ensure_tables — FolderNameError raised before psycopg2.connect called
  EC-002  drop_folder_tables — FolderNameError raised before psycopg2.connect called
"""

import psycopg2
import pytest
from unittest.mock import MagicMock, call, patch

from pgvector_store import (
    FolderNameError,
    PgVectorStore,
    _parse_pgvector_version,
    sanitize_folder_name,
)


# ── Mock helpers ──────────────────────────────────────────────────────────────

def _make_mock_cursor(fetchone_return=None):
    """Return a MagicMock that behaves as a psycopg2 cursor context manager."""
    mock_cursor = MagicMock()
    mock_cursor.fetchone.return_value = fetchone_return
    mock_ctx = MagicMock()
    mock_ctx.__enter__ = MagicMock(return_value=mock_cursor)
    mock_ctx.__exit__ = MagicMock(return_value=False)
    return mock_ctx, mock_cursor


def _make_mock_conn(fetchone_return=None):
    """Return (mock_conn, mock_cursor) with a fully wired mock psycopg2 connection."""
    mock_ctx, mock_cursor = _make_mock_cursor(fetchone_return)
    mock_conn = MagicMock()
    mock_conn.cursor.return_value = mock_ctx
    return mock_conn, mock_cursor


# ── TC-001 through TC-005: sanitize_folder_name — valid inputs ────────────────

@pytest.mark.parametrize("raw, expected", [
    ("chest_xrays",         "chest_xrays"),       # TC-001: simple name unchanged
    ("Chest Xrays",         "chest_xrays"),       # TC-002: spaces → underscores
    ("chest-xrays-2024",    "chest_xrays_2024"),  # TC-003: hyphens → underscores
    ("chest.xrays.v2",      "chest_xrays_v2"),    # TC-004: dots → underscores
    ("Chest Xrays (2024)!", "chest_xrays_2024"),  # TC-005: mixed specials collapsed
    ("CT--Scan",            "ct_scan"),            # consecutive hyphens → single _
    ("  neuro  ",           "neuro"),              # leading/trailing spaces stripped
])
def test_sanitize_folder_name_valid(raw, expected):
    """TC-001..TC-005: sanitize_folder_name transforms valid names correctly."""
    assert sanitize_folder_name(raw) == expected


# ── TC-006 through TC-010: sanitize_folder_name — invalid inputs ──────────────

def test_sanitize_empty_string_raises():
    """TC-006: Empty string raises FolderNameError."""
    with pytest.raises(FolderNameError, match="empty"):
        sanitize_folder_name("")


def test_sanitize_whitespace_only_raises():
    """TC-007: Whitespace-only string raises FolderNameError."""
    with pytest.raises(FolderNameError):
        sanitize_folder_name("   ")


def test_sanitize_all_symbols_raises():
    """TC-008: String containing only symbols (no alphanumeric) raises FolderNameError."""
    with pytest.raises(FolderNameError):
        sanitize_folder_name("!!!---...")


def test_sanitize_digit_leading_result_raises():
    """TC-009: Name whose sanitized form starts with a digit raises FolderNameError."""
    with pytest.raises(FolderNameError, match="digit"):
        sanitize_folder_name("123folder")


def test_sanitize_too_long_raises():
    """TC-010: Sanitized name > 49 characters raises FolderNameError."""
    # 50 lowercase letters — after sanitization still 50 chars, exceeding the 49-char limit
    with pytest.raises(FolderNameError, match="49"):
        sanitize_folder_name("a" * 50)


def test_sanitize_exactly_49_chars_is_valid():
    """EC boundary: sanitized name of exactly 49 characters must not raise."""
    result = sanitize_folder_name("a" * 49)
    assert len(result) == 49


# ── TC-011, TC-012: _parse_pgvector_version ───────────────────────────────────

def test_parse_pgvector_version_valid():
    """TC-011: '0.7.4' parses to (0, 7, 4)."""
    assert _parse_pgvector_version("0.7.4") == (0, 7, 4)


def test_parse_pgvector_version_single_part():
    """Version with fewer than 3 parts is still parsed."""
    assert _parse_pgvector_version("1.0") == (1, 0)


def test_parse_pgvector_version_malformed_raises():
    """TC-012: Non-numeric version string raises ValueError."""
    with pytest.raises(ValueError):
        _parse_pgvector_version("not-a-version")


# ── TC-013 through TC-015: verify_pgvector_extension ─────────────────────────

@patch("pgvector_store.register_vector")
@patch("pgvector_store.psycopg2.connect")
def test_verify_pgvector_extension_ok(mock_connect, mock_register):
    """TC-013: pgvector 0.7.4 is installed → no exception raised."""
    mock_conn, _ = _make_mock_conn(fetchone_return=("0.7.4",))
    mock_connect.return_value = mock_conn

    store = PgVectorStore("postgresql://test:test@localhost/test")
    store.verify_pgvector_extension()  # must not raise

    mock_conn.close.assert_called_once()


@patch("pgvector_store.register_vector")
@patch("pgvector_store.psycopg2.connect")
def test_verify_pgvector_extension_not_installed_raises(mock_connect, mock_register):
    """TC-014: pgvector extension not found → RuntimeError with 'not installed' message."""
    mock_conn, _ = _make_mock_conn(fetchone_return=None)
    mock_connect.return_value = mock_conn

    store = PgVectorStore("postgresql://test:test@localhost/test")
    with pytest.raises(RuntimeError, match="not installed"):
        store.verify_pgvector_extension()

    mock_conn.close.assert_called_once()


@patch("pgvector_store.register_vector")
@patch("pgvector_store.psycopg2.connect")
def test_verify_pgvector_extension_version_too_low_raises(mock_connect, mock_register):
    """TC-015: pgvector 0.6.0 is below the minimum (0.7.0) → RuntimeError."""
    mock_conn, _ = _make_mock_conn(fetchone_return=("0.6.0",))
    mock_connect.return_value = mock_conn

    store = PgVectorStore("postgresql://test:test@localhost/test")
    with pytest.raises(RuntimeError, match="0.7"):
        store.verify_pgvector_extension()

    mock_conn.close.assert_called_once()


# ── TC-016 through TC-019: ensure_tables ─────────────────────────────────────

@patch("pgvector_store.register_vector")
@patch("pgvector_store.psycopg2.connect")
def test_ensure_tables_executes_ddl_for_both_tables(mock_connect, mock_register):
    """TC-016: ensure_tables calls execute twice and commits once."""
    mock_conn, mock_cursor = _make_mock_conn()
    mock_connect.return_value = mock_conn

    store = PgVectorStore("postgresql://test:test@localhost/test")
    store.ensure_tables("chest")

    assert mock_cursor.execute.call_count == 2
    mock_conn.commit.assert_called_once()
    mock_conn.close.assert_called_once()


@patch("pgvector_store.register_vector")
@patch("pgvector_store.psycopg2.connect")
def test_ensure_tables_text_ddl_contains_required_columns(mock_connect, mock_register):
    """TC-017: First execute() SQL contains all 9 required text table columns (AC-1)."""
    mock_conn, mock_cursor = _make_mock_conn()
    mock_connect.return_value = mock_conn

    store = PgVectorStore("postgresql://test:test@localhost/test")
    store.ensure_tables("chest")

    # Capture the first DDL call (text table)
    first_call_args = mock_cursor.execute.call_args_list[0]
    # sql.SQL objects are rendered by psycopg2; extract the string representation
    rendered_sql = str(first_call_args[0][0])

    required_columns = [
        "embedding",
        "vector(384)",
        "chunk_text",
        "source_file",
        "page_num",
        "section",
        "folder_name",
        "file_hash",
        "created_at",
    ]
    for col in required_columns:
        assert col in rendered_sql, (
            f"Text table DDL is missing column/type '{col}'. "
            f"Full SQL: {rendered_sql}"
        )


@patch("pgvector_store.register_vector")
@patch("pgvector_store.psycopg2.connect")
def test_ensure_tables_image_ddl_contains_required_columns(mock_connect, mock_register):
    """TC-018: Second execute() SQL contains all 7 required image table columns (AC-1)."""
    mock_conn, mock_cursor = _make_mock_conn()
    mock_connect.return_value = mock_conn

    store = PgVectorStore("postgresql://test:test@localhost/test")
    store.ensure_tables("chest")

    # Capture the second DDL call (image table)
    second_call_args = mock_cursor.execute.call_args_list[1]
    rendered_sql = str(second_call_args[0][0])

    required_columns = [
        "embedding",
        "vector(512)",
        "image_path",
        "source_file",
        "page_num",
        "folder_name",
        "created_at",
    ]
    for col in required_columns:
        assert col in rendered_sql, (
            f"Image table DDL is missing column/type '{col}'. "
            f"Full SQL: {rendered_sql}"
        )


@patch("pgvector_store.register_vector")
@patch("pgvector_store.psycopg2.connect")
def test_ensure_tables_uses_if_not_exists(mock_connect, mock_register):
    """AC-2 contract: DDL SQL contains 'IF NOT EXISTS' for idempotency."""
    mock_conn, mock_cursor = _make_mock_conn()
    mock_connect.return_value = mock_conn

    store = PgVectorStore("postgresql://test:test@localhost/test")
    store.ensure_tables("chest")

    for i, ddl_call in enumerate(mock_cursor.execute.call_args_list):
        rendered_sql = str(ddl_call[0][0])
        assert "IF NOT EXISTS" in rendered_sql, (
            f"DDL call {i + 1} does not contain 'IF NOT EXISTS'. "
            f"Full SQL: {rendered_sql}"
        )


@patch("pgvector_store.register_vector")
@patch("pgvector_store.psycopg2.connect")
def test_ensure_tables_rollback_on_db_error(mock_connect, mock_register):
    """TC-019: Database error in ensure_tables triggers rollback and re-raises."""
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_cursor.execute.side_effect = psycopg2.Error("Simulated DB error")
    mock_ctx = MagicMock()
    mock_ctx.__enter__ = MagicMock(return_value=mock_cursor)
    mock_ctx.__exit__ = MagicMock(return_value=False)
    mock_conn.cursor.return_value = mock_ctx
    mock_connect.return_value = mock_conn

    store = PgVectorStore("postgresql://test:test@localhost/test")
    with pytest.raises(psycopg2.Error):
        store.ensure_tables("chest")

    mock_conn.rollback.assert_called_once()
    mock_conn.close.assert_called_once()


# ── TC-020, TC-021: drop_folder_tables ───────────────────────────────────────

@patch("pgvector_store.register_vector")
@patch("pgvector_store.psycopg2.connect")
def test_drop_folder_tables_executes_drop_for_both_tables(mock_connect, mock_register):
    """TC-020: drop_folder_tables calls execute twice and commits once."""
    mock_conn, mock_cursor = _make_mock_conn()
    mock_connect.return_value = mock_conn

    store = PgVectorStore("postgresql://test:test@localhost/test")
    store.drop_folder_tables("chest")

    assert mock_cursor.execute.call_count == 2
    mock_conn.commit.assert_called_once()
    mock_conn.close.assert_called_once()


@patch("pgvector_store.register_vector")
@patch("pgvector_store.psycopg2.connect")
def test_drop_folder_tables_sql_contains_drop_if_exists(mock_connect, mock_register):
    """AC-3: DROP DDL uses 'DROP TABLE IF EXISTS' for both tables."""
    mock_conn, mock_cursor = _make_mock_conn()
    mock_connect.return_value = mock_conn

    store = PgVectorStore("postgresql://test:test@localhost/test")
    store.drop_folder_tables("chest")

    for i, drop_call in enumerate(mock_cursor.execute.call_args_list):
        rendered_sql = str(drop_call[0][0])
        assert "DROP TABLE IF EXISTS" in rendered_sql, (
            f"Drop call {i + 1} does not contain 'DROP TABLE IF EXISTS'. "
            f"Full SQL: {rendered_sql}"
        )


@patch("pgvector_store.register_vector")
@patch("pgvector_store.psycopg2.connect")
def test_drop_folder_tables_rollback_on_db_error(mock_connect, mock_register):
    """TC-021: Database error in drop_folder_tables triggers rollback and re-raises."""
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_cursor.execute.side_effect = psycopg2.Error("Simulated DB error")
    mock_ctx = MagicMock()
    mock_ctx.__enter__ = MagicMock(return_value=mock_cursor)
    mock_ctx.__exit__ = MagicMock(return_value=False)
    mock_conn.cursor.return_value = mock_ctx
    mock_connect.return_value = mock_conn

    store = PgVectorStore("postgresql://test:test@localhost/test")
    with pytest.raises(psycopg2.Error):
        store.drop_folder_tables("chest")

    mock_conn.rollback.assert_called_once()
    mock_conn.close.assert_called_once()


# ── EC-001, EC-002: invalid folder name — DB never contacted ──────────────────

@patch("pgvector_store.psycopg2.connect")
def test_ensure_tables_invalid_name_raises_before_db_call(mock_connect):
    """EC-001: FolderNameError raised before psycopg2.connect is called."""
    store = PgVectorStore("postgresql://test:test@localhost/test")
    with pytest.raises(FolderNameError):
        store.ensure_tables("123bad")

    mock_connect.assert_not_called()


@patch("pgvector_store.psycopg2.connect")
def test_drop_folder_tables_invalid_name_raises_before_db_call(mock_connect):
    """EC-002: FolderNameError raised before psycopg2.connect is called."""
    store = PgVectorStore("postgresql://test:test@localhost/test")
    with pytest.raises(FolderNameError):
        store.drop_folder_tables("!!!")

    mock_connect.assert_not_called()


# ── Table naming: ensure correct table names are used ─────────────────────────

@patch("pgvector_store.register_vector")
@patch("pgvector_store.psycopg2.connect")
def test_ensure_tables_uses_sanitized_name_in_table_identifiers(mock_connect, mock_register):
    """ensure_tables derives table names from the sanitized folder name."""
    mock_conn, mock_cursor = _make_mock_conn()
    mock_connect.return_value = mock_conn

    store = PgVectorStore("postgresql://test:test@localhost/test")
    store.ensure_tables("Chest Xrays (2024)")  # sanitizes to chest_xrays_2024

    all_sql = " ".join(str(c[0][0]) for c in mock_cursor.execute.call_args_list)
    assert "chest_xrays_2024_text_vectors" in all_sql
    assert "chest_xrays_2024_image_vectors" in all_sql


@patch("pgvector_store.register_vector")
@patch("pgvector_store.psycopg2.connect")
def test_drop_folder_tables_uses_sanitized_name(mock_connect, mock_register):
    """drop_folder_tables derives DROP table names from the sanitized folder name."""
    mock_conn, mock_cursor = _make_mock_conn()
    mock_connect.return_value = mock_conn

    store = PgVectorStore("postgresql://test:test@localhost/test")
    store.drop_folder_tables("Chest-Xrays")

    all_sql = " ".join(str(c[0][0]) for c in mock_cursor.execute.call_args_list)
    assert "chest_xrays_text_vectors" in all_sql
    assert "chest_xrays_image_vectors" in all_sql
