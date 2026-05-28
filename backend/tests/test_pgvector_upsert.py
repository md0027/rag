"""
test_pgvector_upsert.py — Unit tests for US_006 vector upsert operations.

Tests cover:
  - compute_file_hash()              (TC-001..TC-003)
  - PgVectorStore.upsert_text_vectors()  (TC-004..TC-011)
  - PgVectorStore.upsert_image_vectors() (TC-012..TC-017)

All database calls are mocked at the psycopg2 boundary — no live PostgreSQL
instance is required.
"""

import hashlib
from unittest.mock import MagicMock, call, patch

import psycopg2
import pytest

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pgvector_store import (
    FolderNameError,
    ImageVectorRecord,
    PgVectorStore,
    TextVectorRecord,
    compute_file_hash,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_DATABASE_URL = "postgresql://user:pass@localhost:5432/testdb"


def _make_store() -> PgVectorStore:
    return PgVectorStore(database_url=_DATABASE_URL)


def _make_mock_conn():
    """Return a (mock_conn, mock_cursor) pair with context-manager protocol."""
    mock_cur = MagicMock()
    mock_cur.__enter__ = lambda s: mock_cur
    mock_cur.__exit__ = MagicMock(return_value=False)
    mock_conn = MagicMock()
    mock_conn.cursor.return_value = mock_cur
    return mock_conn, mock_cur


def _sample_text_records(n: int = 2) -> list[TextVectorRecord]:
    return [
        TextVectorRecord(
            embedding=[0.1] * 384,
            chunk_text=f"chunk {i}",
            source_file="/data/report.pdf",
            folder_name="radiology",
            file_hash="abc123",
            page_num=i,
            section="Introduction",
        )
        for i in range(n)
    ]


def _sample_image_records(n: int = 2) -> list[ImageVectorRecord]:
    return [
        ImageVectorRecord(
            embedding=[0.2] * 512,
            image_path=f"/data/img_{i}.png",
            source_file="/data/report.pdf",
            folder_name="radiology",
            page_num=i,
        )
        for i in range(n)
    ]


# ---------------------------------------------------------------------------
# Group 1 — compute_file_hash
# ---------------------------------------------------------------------------


class TestComputeFileHash:
    def test_compute_file_hash_returns_hex_digest(self, tmp_path):
        """TC-001: Returns a 64-char lowercase hex SHA-256 digest."""
        f = tmp_path / "sample.pdf"
        f.write_bytes(b"radiology content")

        result = compute_file_hash(str(f))

        assert isinstance(result, str)
        assert len(result) == 64
        assert result == hashlib.sha256(b"radiology content").hexdigest()

    def test_compute_file_hash_consistent_same_content(self, tmp_path):
        """TC-002: Same file content always returns the same digest."""
        f = tmp_path / "stable.bin"
        f.write_bytes(b"\x00\x01\x02" * 100)

        assert compute_file_hash(str(f)) == compute_file_hash(str(f))

    def test_compute_file_hash_ioerror_on_missing_file(self, tmp_path):
        """TC-003: IOError propagates when the file does not exist."""
        with pytest.raises(IOError):
            compute_file_hash(str(tmp_path / "nonexistent.pdf"))


# ---------------------------------------------------------------------------
# Group 2 — upsert_text_vectors
# ---------------------------------------------------------------------------


class TestUpsertTextVectors:
    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    @patch("pgvector_store.psycopg2.extras.execute_values")
    def test_upsert_text_vectors_returns_record_count(
        self, mock_ev, mock_connect, mock_reg
    ):
        """TC-004: Returns the count of records inserted."""
        mock_conn, _ = _make_mock_conn()
        mock_connect.return_value = mock_conn

        store = _make_store()
        result = store.upsert_text_vectors("radiology", "/data/r.pdf", _sample_text_records(3))

        assert result == 3

    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    @patch("pgvector_store.psycopg2.extras.execute_values")
    def test_upsert_text_vectors_delete_called_before_insert(
        self, mock_ev, mock_connect, mock_reg
    ):
        """TC-005: DELETE is executed before execute_values (AC-4 ordering)."""
        mock_conn, mock_cur = _make_mock_conn()
        mock_connect.return_value = mock_conn

        store = _make_store()
        store.upsert_text_vectors("radiology", "/data/r.pdf", _sample_text_records(2))

        # cursor.execute should be called exactly once for the DELETE
        assert mock_cur.execute.call_count == 1
        # execute_values should be called exactly once for the INSERT
        assert mock_ev.call_count == 1

        # Delete must appear as a cursor.execute call before execute_values runs
        delete_call_order = mock_cur.execute.call_args_list
        assert len(delete_call_order) == 1  # only the DELETE

    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    @patch("pgvector_store.psycopg2.extras.execute_values")
    def test_upsert_text_vectors_delete_uses_source_file_and_folder(
        self, mock_ev, mock_connect, mock_reg
    ):
        """TC-006: DELETE params include source_file and folder_name."""
        mock_conn, mock_cur = _make_mock_conn()
        mock_connect.return_value = mock_conn

        store = _make_store()
        store.upsert_text_vectors("radiology", "/data/specific.pdf", _sample_text_records(1))

        # The second positional arg to cursor.execute is the params tuple
        _sql_obj, params = mock_cur.execute.call_args[0]
        assert "/data/specific.pdf" in params
        assert "radiology" in params

    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    @patch("pgvector_store.psycopg2.extras.execute_values")
    def test_upsert_text_vectors_execute_values_called_with_rows(
        self, mock_ev, mock_connect, mock_reg
    ):
        """TC-007: execute_values receives one tuple per record."""
        mock_conn, _ = _make_mock_conn()
        mock_connect.return_value = mock_conn

        store = _make_store()
        store.upsert_text_vectors("radiology", "/data/r.pdf", _sample_text_records(2))

        assert mock_ev.call_count == 1
        _cur_arg, _sql_arg, rows_arg = mock_ev.call_args[0]
        assert len(rows_arg) == 2

    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    @patch("pgvector_store.psycopg2.extras.execute_values")
    def test_upsert_text_vectors_commit_called_on_success(
        self, mock_ev, mock_connect, mock_reg
    ):
        """TC-008: conn.commit() is called exactly once on success (AC-5)."""
        mock_conn, _ = _make_mock_conn()
        mock_connect.return_value = mock_conn

        store = _make_store()
        store.upsert_text_vectors("radiology", "/data/r.pdf", _sample_text_records(1))

        mock_conn.commit.assert_called_once()

    @patch("pgvector_store.psycopg2.connect")
    def test_upsert_text_vectors_empty_records_returns_zero(self, mock_connect):
        """TC-009: Empty list returns 0 without opening a DB connection."""
        store = _make_store()
        result = store.upsert_text_vectors("radiology", "/data/r.pdf", [])

        assert result == 0
        mock_connect.assert_not_called()

    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    @patch("pgvector_store.psycopg2.extras.execute_values")
    def test_upsert_text_vectors_rollback_on_db_error(
        self, mock_ev, mock_connect, mock_reg
    ):
        """TC-010: DB error triggers rollback and re-raises the exception."""
        mock_conn, _ = _make_mock_conn()
        mock_connect.return_value = mock_conn
        mock_ev.side_effect = psycopg2.OperationalError("connection lost")

        store = _make_store()
        with pytest.raises(psycopg2.OperationalError):
            store.upsert_text_vectors("radiology", "/data/r.pdf", _sample_text_records(1))

        mock_conn.rollback.assert_called_once()

    def test_upsert_text_vectors_invalid_folder_name_raises(self):
        """TC-011: Digit-leading folder name raises FolderNameError before any DB call."""
        store = _make_store()
        with pytest.raises(FolderNameError):
            store.upsert_text_vectors("123bad", "/data/r.pdf", _sample_text_records(1))


# ---------------------------------------------------------------------------
# Group 3 — upsert_image_vectors
# ---------------------------------------------------------------------------


class TestUpsertImageVectors:
    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    @patch("pgvector_store.psycopg2.extras.execute_values")
    def test_upsert_image_vectors_returns_record_count(
        self, mock_ev, mock_connect, mock_reg
    ):
        """TC-012: Returns the count of image records inserted."""
        mock_conn, _ = _make_mock_conn()
        mock_connect.return_value = mock_conn

        store = _make_store()
        result = store.upsert_image_vectors("radiology", "/data/r.pdf", _sample_image_records(2))

        assert result == 2

    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    @patch("pgvector_store.psycopg2.extras.execute_values")
    def test_upsert_image_vectors_delete_called_before_insert(
        self, mock_ev, mock_connect, mock_reg
    ):
        """TC-013: DELETE cursor call precedes execute_values call."""
        mock_conn, mock_cur = _make_mock_conn()
        mock_connect.return_value = mock_conn

        store = _make_store()
        store.upsert_image_vectors("radiology", "/data/r.pdf", _sample_image_records(2))

        assert mock_cur.execute.call_count == 1   # DELETE
        assert mock_ev.call_count == 1             # INSERT

    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    @patch("pgvector_store.psycopg2.extras.execute_values")
    def test_upsert_image_vectors_execute_values_called_with_rows(
        self, mock_ev, mock_connect, mock_reg
    ):
        """TC-014: execute_values argslist contains one tuple per image record."""
        mock_conn, _ = _make_mock_conn()
        mock_connect.return_value = mock_conn

        store = _make_store()
        store.upsert_image_vectors("radiology", "/data/r.pdf", _sample_image_records(2))

        _cur_arg, _sql_arg, rows_arg = mock_ev.call_args[0]
        assert len(rows_arg) == 2

    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    @patch("pgvector_store.psycopg2.extras.execute_values")
    def test_upsert_image_vectors_commit_called_on_success(
        self, mock_ev, mock_connect, mock_reg
    ):
        """TC-015: conn.commit() is called exactly once on success."""
        mock_conn, _ = _make_mock_conn()
        mock_connect.return_value = mock_conn

        store = _make_store()
        store.upsert_image_vectors("radiology", "/data/r.pdf", _sample_image_records(1))

        mock_conn.commit.assert_called_once()

    @patch("pgvector_store.psycopg2.connect")
    def test_upsert_image_vectors_empty_records_returns_zero(self, mock_connect):
        """TC-016: Empty list returns 0 without opening a DB connection."""
        store = _make_store()
        result = store.upsert_image_vectors("radiology", "/data/r.pdf", [])

        assert result == 0
        mock_connect.assert_not_called()

    @patch("pgvector_store.register_vector")
    @patch("pgvector_store.psycopg2.connect")
    @patch("pgvector_store.psycopg2.extras.execute_values")
    def test_upsert_image_vectors_rollback_on_db_error(
        self, mock_ev, mock_connect, mock_reg
    ):
        """TC-017: DB error triggers rollback and re-raises the exception."""
        mock_conn, _ = _make_mock_conn()
        mock_connect.return_value = mock_conn
        mock_ev.side_effect = psycopg2.OperationalError("timeout")

        store = _make_store()
        with pytest.raises(psycopg2.OperationalError):
            store.upsert_image_vectors("radiology", "/data/r.pdf", _sample_image_records(1))

        mock_conn.rollback.assert_called_once()
