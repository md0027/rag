"""
test_image_retriever.py — Unit tests for backend/image_retriever.py (US_017).

All tests inject a MagicMock connection via the ``conn`` parameter so no real
PostgreSQL instance is needed.

Coverage:
  TC-014  single folder_name → returns dicts with all 5 required keys
  TC-015  score field is a Python float
  TC-016  default top_k=3 is the last SQL parameter
  TC-017  cross-folder folder_names list → SQL contains UNION ALL
  TC-018  empty table (fetchall=[]) → empty list returned
  TC-019  no folder argument → ValueError
  TC-020  wrong vector dimension (384) → ValueError mentioning expected 512
  TC-021  table not found (fetchone=None) → ValueError mentioning table name
  TC-022  2D (1,512) array input is accepted and flattened
"""

import os
import sys
from unittest.mock import MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from image_retriever import search_images


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_FOLDER = "radiology"
_IMAGE_ROW = ("/data/img/page1.png", "scan.pdf", 1, "radiology", 0.08)


def _make_conn(fetchone_val=(1,), fetchall_val=None):
    """Build a mock psycopg2 connection whose cursor yields controlled data."""
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cur)
    mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
    mock_cur.fetchone.return_value = fetchone_val
    mock_cur.fetchall.return_value = fetchall_val if fetchall_val is not None else [_IMAGE_ROW]
    return mock_conn, mock_cur


def _image_vec(dim=512):
    return np.zeros(dim, dtype=np.float32)


# ---------------------------------------------------------------------------
# TC-014 — single folder, correct return schema
# ---------------------------------------------------------------------------


def test_search_images_single_folder_returns_rows():
    """TC-014: Returns list of dicts with all 5 required keys."""
    conn, _ = _make_conn()
    results = search_images(_image_vec(), folder_name=_FOLDER, conn=conn)

    assert len(results) == 1
    row = results[0]
    assert set(row.keys()) == {"image_path", "source_file", "page_num", "folder_name", "score"}
    assert row["image_path"] == "/data/img/page1.png"
    assert row["source_file"] == "scan.pdf"
    assert row["page_num"] == 1
    assert row["folder_name"] == "radiology"


# ---------------------------------------------------------------------------
# TC-015 — score is float
# ---------------------------------------------------------------------------


def test_search_images_score_is_float():
    """TC-015: score field is a Python float."""
    conn, _ = _make_conn()
    results = search_images(_image_vec(), folder_name=_FOLDER, conn=conn)
    assert isinstance(results[0]["score"], float)


# ---------------------------------------------------------------------------
# TC-016 — default top_k=3
# ---------------------------------------------------------------------------


def test_search_images_default_top_k_is_3():
    """TC-016: The last SQL parameter is 3 when top_k is not supplied."""
    conn, cur = _make_conn()
    search_images(_image_vec(), folder_name=_FOLDER, conn=conn)

    params = cur.execute.call_args_list[-1][0][1]
    assert params[-1] == 3


# ---------------------------------------------------------------------------
# TC-017 — cross-folder UNION ALL
# ---------------------------------------------------------------------------


def test_search_images_cross_folder_union():
    """TC-017: folder_names with 2 folders → SQL contains UNION ALL."""
    conn, cur = _make_conn()
    search_images(_image_vec(), folder_names=["radiology", "anatomy"], conn=conn)

    search_sql = cur.execute.call_args_list[-1][0][0]
    rendered = search_sql.as_string(conn)
    assert "UNION ALL" in rendered


# ---------------------------------------------------------------------------
# TC-018 — empty table
# ---------------------------------------------------------------------------


def test_search_images_empty_table_returns_empty_list():
    """TC-018: fetchall=[] → function returns []."""
    conn, _ = _make_conn(fetchall_val=[])
    results = search_images(_image_vec(), folder_name=_FOLDER, conn=conn)
    assert results == []


# ---------------------------------------------------------------------------
# TC-019 — no folder argument
# ---------------------------------------------------------------------------


def test_search_images_no_folder_raises():
    """TC-019: Neither folder_name nor folder_names → ValueError."""
    with pytest.raises(ValueError, match="folder_name or folder_names"):
        search_images(_image_vec())


# ---------------------------------------------------------------------------
# TC-020 — wrong vector dimension
# ---------------------------------------------------------------------------


def test_search_images_wrong_dimension_raises():
    """TC-020: 384-dim input → ValueError mentioning expected 512 and got 384."""
    with pytest.raises(ValueError, match="512") as exc_info:
        search_images(_image_vec(dim=384), folder_name=_FOLDER)
    assert "384" in str(exc_info.value)


# ---------------------------------------------------------------------------
# TC-021 — table not found
# ---------------------------------------------------------------------------


def test_search_images_table_not_found_raises():
    """TC-021: fetchone=None → ValueError with table name."""
    conn, _ = _make_conn(fetchone_val=None)
    with pytest.raises(ValueError, match="radiology_image_vectors"):
        search_images(_image_vec(), folder_name=_FOLDER, conn=conn)


# ---------------------------------------------------------------------------
# TC-022 — 2D array input
# ---------------------------------------------------------------------------


def test_search_images_2d_array_input_accepted():
    """TC-022: A (1,512) shaped array is flattened and accepted without error."""
    vec_2d = np.zeros((1, 512), dtype=np.float32)
    conn, _ = _make_conn()
    results = search_images(vec_2d, folder_name=_FOLDER, conn=conn)
    assert len(results) == 1
