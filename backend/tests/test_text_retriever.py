"""
test_text_retriever.py — Unit tests for backend/text_retriever.py (US_017).

All tests inject a MagicMock connection via the ``conn`` parameter so no real
PostgreSQL instance is needed.

Coverage:
  TC-001  single folder_name → returns dicts with all 7 keys
  TC-002  score field is a Python float
  TC-003  default top_k=5 is the last SQL parameter
  TC-004  custom top_k appears as the final SQL parameter
  TC-005  cross-folder folder_names list → SQL contains UNION ALL
  TC-006  single-item folder_names list → same result as scalar folder_name
  TC-007  empty table (fetchall=[]) → empty list returned
  TC-008  top_k larger than available rows → all rows returned, no padding
  TC-009  no folder argument → ValueError
  TC-010  empty folder_names list → ValueError
  TC-011  wrong vector dimension (512) → ValueError mentioning expected 384
  TC-012  table not found (fetchone=None) → ValueError mentioning table name
  TC-013  folder name with spaces → sanitized identifier used in SQL
"""

import os
import sys
from unittest.mock import MagicMock, call

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

import text_retriever
from text_retriever import search_text


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_FOLDER = "anatomy"
_TEXT_ROW = ("chunk one text", "report.pdf", 1, "FINDINGS", "anatomy", "abc123", 0.12)


def _make_conn(fetchone_val=(1,), fetchall_val=None):
    """Build a mock psycopg2 connection whose cursor yields controlled data."""
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cur)
    mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
    mock_cur.fetchone.return_value = fetchone_val
    mock_cur.fetchall.return_value = fetchall_val if fetchall_val is not None else [_TEXT_ROW]
    return mock_conn, mock_cur


def _text_vec(dim=384):
    return np.zeros(dim, dtype=np.float32)


# ---------------------------------------------------------------------------
# TC-001 — single folder, correct return schema
# ---------------------------------------------------------------------------


def test_search_text_single_folder_returns_rows():
    """TC-001: Returns list of dicts with all 7 required keys."""
    conn, _ = _make_conn()
    results = search_text(_text_vec(), folder_name=_FOLDER, conn=conn)

    assert len(results) == 1
    row = results[0]
    assert set(row.keys()) == {
        "chunk_text", "source_file", "page_num", "section",
        "folder_name", "file_hash", "score",
    }
    assert row["chunk_text"] == "chunk one text"
    assert row["source_file"] == "report.pdf"
    assert row["page_num"] == 1
    assert row["section"] == "FINDINGS"
    assert row["folder_name"] == "anatomy"
    assert row["file_hash"] == "abc123"


# ---------------------------------------------------------------------------
# TC-002 — score is float
# ---------------------------------------------------------------------------


def test_search_text_score_is_float():
    """TC-002: score field is a Python float (not psycopg2 Decimal or string)."""
    conn, _ = _make_conn()
    results = search_text(_text_vec(), folder_name=_FOLDER, conn=conn)
    assert isinstance(results[0]["score"], float)


# ---------------------------------------------------------------------------
# TC-003 — default top_k=5
# ---------------------------------------------------------------------------


def test_search_text_default_top_k_passed_to_sql():
    """TC-003: The last SQL parameter is 5 when top_k is not supplied."""
    conn, cur = _make_conn()
    search_text(_text_vec(), folder_name=_FOLDER, conn=conn)

    # cur.execute is called at least twice: once for the table check, once for search.
    # The search call has params ending with top_k.
    search_call_args = cur.execute.call_args_list[-1]
    params = search_call_args[0][1]  # positional arg 1 of the last execute call
    assert params[-1] == 5


# ---------------------------------------------------------------------------
# TC-004 — custom top_k
# ---------------------------------------------------------------------------


def test_search_text_custom_top_k():
    """TC-004: Custom top_k=2 appears as the final SQL parameter."""
    conn, cur = _make_conn()
    search_text(_text_vec(), folder_name=_FOLDER, top_k=2, conn=conn)

    params = cur.execute.call_args_list[-1][0][1]
    assert params[-1] == 2


# ---------------------------------------------------------------------------
# TC-005 — cross-folder UNION ALL
# ---------------------------------------------------------------------------


def test_search_text_cross_folder_union():
    """TC-005: folder_names with 2 folders → SQL contains UNION ALL."""
    conn, cur = _make_conn()
    search_text(_text_vec(), folder_names=["anatomy", "radiology"], conn=conn)

    # Get the sql.Composed object passed to the last execute call.
    search_sql = cur.execute.call_args_list[-1][0][0]
    # Render to string using the mock connection (psycopg2.sql.Composed.as_string).
    rendered = search_sql.as_string(conn)
    assert "UNION ALL" in rendered


# ---------------------------------------------------------------------------
# TC-006 — single-item folder_names list equals scalar folder_name
# ---------------------------------------------------------------------------


def test_search_text_single_folder_names_list_equals_scalar():
    """TC-006: folder_names=["anatomy"] returns the same data as folder_name="anatomy"."""
    conn_a, _ = _make_conn()
    conn_b, _ = _make_conn()
    result_scalar = search_text(_text_vec(), folder_name=_FOLDER, conn=conn_a)
    result_list = search_text(_text_vec(), folder_names=[_FOLDER], conn=conn_b)
    assert result_scalar == result_list


# ---------------------------------------------------------------------------
# TC-007 — empty table
# ---------------------------------------------------------------------------


def test_search_text_empty_table_returns_empty_list():
    """TC-007: fetchall=[] → function returns []."""
    conn, _ = _make_conn(fetchall_val=[])
    results = search_text(_text_vec(), folder_name=_FOLDER, conn=conn)
    assert results == []


# ---------------------------------------------------------------------------
# TC-008 — top_k larger than row count
# ---------------------------------------------------------------------------


def test_search_text_top_k_larger_than_rows():
    """TC-008: 3 rows returned when top_k=5 — no padding, no error."""
    rows = [
        ("c1", "f.pdf", 1, None, "anatomy", "h1", 0.1),
        ("c2", "f.pdf", 2, None, "anatomy", "h1", 0.2),
        ("c3", "f.pdf", 3, None, "anatomy", "h1", 0.3),
    ]
    conn, _ = _make_conn(fetchall_val=rows)
    results = search_text(_text_vec(), folder_name=_FOLDER, top_k=5, conn=conn)
    assert len(results) == 3


# ---------------------------------------------------------------------------
# TC-009 — no folder argument
# ---------------------------------------------------------------------------


def test_search_text_no_folder_raises():
    """TC-009: Neither folder_name nor folder_names → ValueError."""
    with pytest.raises(ValueError, match="folder_name or folder_names"):
        search_text(_text_vec())


# ---------------------------------------------------------------------------
# TC-010 — empty folder_names list
# ---------------------------------------------------------------------------


def test_search_text_empty_folder_names_raises():
    """TC-010: folder_names=[] → ValueError."""
    conn, _ = _make_conn()
    with pytest.raises(ValueError, match="empty"):
        search_text(_text_vec(), folder_names=[], conn=conn)


# ---------------------------------------------------------------------------
# TC-011 — wrong vector dimension
# ---------------------------------------------------------------------------


def test_search_text_wrong_dimension_raises():
    """TC-011: 512-dim input → ValueError mentioning expected 384 and got 512."""
    with pytest.raises(ValueError, match="384") as exc_info:
        search_text(_text_vec(dim=512), folder_name=_FOLDER)
    assert "512" in str(exc_info.value)


# ---------------------------------------------------------------------------
# TC-012 — table not found
# ---------------------------------------------------------------------------


def test_search_text_table_not_found_raises():
    """TC-012: fetchone=None (table absent) → ValueError with table name."""
    conn, _ = _make_conn(fetchone_val=None)
    with pytest.raises(ValueError, match="anatomy_text_vectors"):
        search_text(_text_vec(), folder_name=_FOLDER, conn=conn)


# ---------------------------------------------------------------------------
# TC-013 — folder name sanitization
# ---------------------------------------------------------------------------


def test_search_text_folder_name_sanitized():
    """TC-013: Folder name 'My Folder' is sanitized to 'my_folder' in SQL."""
    conn, cur = _make_conn()
    search_text(_text_vec(), folder_name="My Folder", conn=conn)

    # The information_schema table check is the first execute call;
    # its first parameter should be the sanitized table name.
    first_call_params = cur.execute.call_args_list[0][0][1]
    assert first_call_params[0] == "my_folder_text_vectors"
