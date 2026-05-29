"""
test_pgvector_indexes.py — Unit tests for US_008 HNSW & GIN index creation.

Tests cover:
  - _SQL_HNSW / _SQL_GIN template constant content  (TC-001..TC-008)
  - PgVectorStore.create_indexes()                   (TC-009..TC-015)

SQL template tests are pure string assertions — no DB connection required.
create_indexes tests mock psycopg2 at the module boundary.
"""

from unittest.mock import MagicMock, patch

import psycopg2
import pytest

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from psycopg2 import sql as psql

from pgvector_store import (
    FolderNameError,
    PgVectorStore,
    _HNSW_EF_CONSTRUCTION,
    _HNSW_M,
    _SQL_GIN,
    _SQL_HNSW,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_DATABASE_URL = "postgresql://user:pass@localhost:5432/testdb"


def _make_mock_conn():
    """Return a (mock_conn, mock_cursor) pair with context-manager protocol."""
    mock_cur = MagicMock()
    mock_cur.__enter__ = lambda s: mock_cur
    mock_cur.__exit__ = MagicMock(return_value=False)
    mock_conn = MagicMock()
    mock_conn.cursor.return_value = mock_cur
    return mock_conn, mock_cur


def _extract_identifiers(composed) -> list[str]:
    """Return all identifier strings found in a psycopg2.sql.Composed object.

    Walks the ``.seq`` attribute and collects all ``Identifier.strings`` values,
    enabling assertions like ``"radiology_text_vectors" in identifiers`` without
    rendering the full SQL string (which would require a live connection).
    """
    result = []
    for part in composed.seq:
        if isinstance(part, psql.Identifier):
            result.extend(part.strings)
    return result


def _make_store() -> PgVectorStore:
    return PgVectorStore(database_url=_DATABASE_URL)


# ---------------------------------------------------------------------------
# Group 1 — SQL template constant assertions
# ---------------------------------------------------------------------------


class TestSqlTemplateConstants:
    def test_sql_hnsw_contains_hnsw_keyword(self):
        """TC-001: _SQL_HNSW contains 'hnsw' keyword."""
        assert "hnsw" in _SQL_HNSW

    def test_sql_hnsw_contains_cosine_ops(self):
        """TC-002: _SQL_HNSW uses vector_cosine_ops operator class."""
        assert "vector_cosine_ops" in _SQL_HNSW

    def test_sql_hnsw_contains_if_not_exists(self):
        """TC-003: _SQL_HNSW uses CREATE INDEX IF NOT EXISTS for idempotency."""
        assert "IF NOT EXISTS" in _SQL_HNSW

    def test_sql_hnsw_contains_m_param(self):
        """TC-004: _SQL_HNSW embeds the _HNSW_M constant value."""
        assert f"m={_HNSW_M}" in _SQL_HNSW

    def test_sql_hnsw_contains_ef_param(self):
        """TC-005: _SQL_HNSW embeds the _HNSW_EF_CONSTRUCTION constant value."""
        assert f"ef_construction={_HNSW_EF_CONSTRUCTION}" in _SQL_HNSW

    def test_sql_gin_contains_gin_keyword(self):
        """TC-006: _SQL_GIN specifies gin index type."""
        assert "gin" in _SQL_GIN

    def test_sql_gin_contains_tsvector_expression(self):
        """TC-007: _SQL_GIN uses to_tsvector on chunk_text."""
        assert "to_tsvector" in _SQL_GIN
        assert "chunk_text" in _SQL_GIN

    def test_sql_gin_contains_if_not_exists(self):
        """TC-008: _SQL_GIN uses CREATE INDEX IF NOT EXISTS for idempotency."""
        assert "IF NOT EXISTS" in _SQL_GIN


# ---------------------------------------------------------------------------
# Group 2 — create_indexes behaviour (mocked psycopg2)
# ---------------------------------------------------------------------------


class TestCreateIndexes:
    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    def test_create_indexes_calls_execute_three_times(
        self, mock_connect, mock_reg
    ):
        """TC-009: execute called exactly once per index (3 total)."""
        mock_conn, mock_cur = _make_mock_conn()
        mock_connect.return_value = mock_conn

        _make_store().create_indexes("radiology")

        assert mock_cur.execute.call_count == 3

    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    def test_create_indexes_commit_on_success(self, mock_connect, mock_reg):
        """TC-010: conn.commit() called exactly once on success."""
        mock_conn, _ = _make_mock_conn()
        mock_connect.return_value = mock_conn

        _make_store().create_indexes("radiology")

        mock_conn.commit.assert_called_once()

    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    def test_create_indexes_rollback_on_error(self, mock_connect, mock_reg):
        """TC-011: DB error triggers rollback and re-raises."""
        mock_conn, mock_cur = _make_mock_conn()
        mock_connect.return_value = mock_conn
        mock_cur.execute.side_effect = psycopg2.OperationalError("timeout")

        with pytest.raises(psycopg2.OperationalError):
            _make_store().create_indexes("radiology")

        mock_conn.rollback.assert_called_once()

    def test_create_indexes_invalid_folder_raises(self):
        """TC-012: Digit-leading folder name raises FolderNameError before DB call."""
        with pytest.raises(FolderNameError):
            _make_store().create_indexes("123bad")

    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    def test_create_indexes_text_table_identifier_in_first_call(
        self, mock_connect, mock_reg
    ):
        """TC-013: First execute call references the text_vectors table identifier."""
        mock_conn, mock_cur = _make_mock_conn()
        mock_connect.return_value = mock_conn

        _make_store().create_indexes("radiology")

        first_composed = mock_cur.execute.call_args_list[0][0][0]
        identifiers = _extract_identifiers(first_composed)
        assert "radiology_text_vectors" in identifiers

    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    def test_create_indexes_image_table_identifier_in_second_call(
        self, mock_connect, mock_reg
    ):
        """TC-014: Second execute call references the image_vectors table identifier."""
        mock_conn, mock_cur = _make_mock_conn()
        mock_connect.return_value = mock_conn

        _make_store().create_indexes("radiology")

        second_composed = mock_cur.execute.call_args_list[1][0][0]
        identifiers = _extract_identifiers(second_composed)
        assert "radiology_image_vectors" in identifiers

    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    def test_create_indexes_gin_uses_text_table(self, mock_connect, mock_reg):
        """TC-015: Third execute call (GIN) references text_vectors table, not image."""
        mock_conn, mock_cur = _make_mock_conn()
        mock_connect.return_value = mock_conn

        _make_store().create_indexes("radiology")

        third_composed = mock_cur.execute.call_args_list[2][0][0]
        identifiers = _extract_identifiers(third_composed)
        assert "radiology_text_vectors" in identifiers
        assert "radiology_image_vectors" not in identifiers
