"""
test_fusion.py — Unit tests for backend/fusion.py (US_018).

rrf_merge and fuse_modalities are pure Python — no mocking needed.
_fts_search_text and hybrid_search_text are tested with injected mock connections.
search routing is tested by patching fusion.hybrid_search_text, fusion.search_text,
and fusion.search_images at the module level.

Coverage:
  TC-001  rrf_merge: shared candidate combines ranks from both lists
  TC-002  rrf_merge: output sorted by descending rrf_score
  TC-003  rrf_merge: rrf_score field present on every result
  TC-004  rrf_merge: empty fts_results → vector-only scoring (absent rank = k)
  TC-005  rrf_merge: empty vector_results → fts-only scoring
  TC-006  rrf_merge: both empty → []
  TC-007  rrf_merge: custom k changes score magnitudes
  TC-008  fuse_modalities: assigns result_type to text and image entries
  TC-009  fuse_modalities: dedup keeps higher-rrf_score entry per (source_file, page_num)
  TC-010  fuse_modalities: non-overlapping entries all retained
  TC-011  fuse_modalities: output sorted by descending relevance
  TC-012  fuse_modalities: both empty → []
  TC-013  fuse_modalities: text-only input → all tagged "text"
  TC-014  fuse_modalities: image cosine score vs text rrf_score comparison
  TC-015  _fts_search_text: returns correctly shaped dicts from mock cursor
  TC-016  _fts_search_text: DB exception → returns [], no re-raise
  TC-017  hybrid_search_text: rrf_score present; result sliced to top_k
  TC-018  hybrid_search_text: FTS empty → vector-only RRF result returned
  TC-019  search modality="text" → only hybrid called; result_type="text"
  TC-020  search modality="images" → only search_images called; result_type="image"
  TC-021  search modality="both" → both called; fuse_modalities output
  TC-022  search invalid modality → ValueError
  TC-023  search modality="both" without image_query_vec → ValueError
  TC-024  search use_hybrid=False → search_text called, not hybrid_search_text
"""

import os
import sys
from unittest.mock import MagicMock, patch, call

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from fusion import (
    _fts_search_text,
    _get_relevance_score,
    fuse_modalities,
    hybrid_search_text,
    rrf_merge,
    search,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_K = 60


def _text_row(chunk="chunk A", source="f.pdf", page=1, section="FINDINGS",
              folder="anatomy", fhash="h1", score=0.12):
    return {
        "chunk_text": chunk, "source_file": source, "page_num": page,
        "section": section, "folder_name": folder, "file_hash": fhash,
        "score": score,
    }


def _image_row(img="/img/p1.png", source="f.pdf", page=1, folder="anatomy", score=0.08):
    return {
        "image_path": img, "source_file": source, "page_num": page,
        "folder_name": folder, "score": score,
    }


def _make_conn(fetchone_val=(1,), fetchall_values=None):
    """Build a MagicMock psycopg2 connection.

    fetchall_values: list of return values cycled through sequential fetchall calls.
    """
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_conn.cursor.return_value.__enter__ = MagicMock(return_value=mock_cur)
    mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)
    mock_cur.fetchone.return_value = fetchone_val
    if fetchall_values is not None:
        mock_cur.fetchall.side_effect = fetchall_values
    else:
        mock_cur.fetchall.return_value = []
    return mock_conn, mock_cur


# ---------------------------------------------------------------------------
# TC-001 — rrf_merge: shared candidate combines both ranks
# ---------------------------------------------------------------------------


def test_rrf_merge_shared_candidate_combines_ranks():
    """TC-001: Candidate at rank 1 in both lists scores 2/(k+1)."""
    row = _text_row()
    results = rrf_merge([row], [row])
    assert len(results) == 1
    expected = 1.0 / (_K + 1) + 1.0 / (_K + 1)
    assert abs(results[0]["rrf_score"] - expected) < 1e-9


# ---------------------------------------------------------------------------
# TC-002 — rrf_merge: sorted descending
# ---------------------------------------------------------------------------


def test_rrf_merge_sorted_descending():
    """TC-002: Results are ordered by descending rrf_score."""
    r1 = _text_row("chunk A", "a.pdf")
    r2 = _text_row("chunk B", "b.pdf")
    results = rrf_merge([r1, r2], [r2, r1])  # r1 rank1/rank2, r2 rank2/rank1
    scores = [r["rrf_score"] for r in results]
    assert scores == sorted(scores, reverse=True)


# ---------------------------------------------------------------------------
# TC-003 — rrf_merge: rrf_score on every result
# ---------------------------------------------------------------------------


def test_rrf_merge_rrf_score_field_present():
    """TC-003: Every result dict has rrf_score populated."""
    rows = [_text_row(f"chunk {i}", f"{i}.pdf") for i in range(3)]
    results = rrf_merge(rows, rows[::-1])
    for r in results:
        assert "rrf_score" in r
        assert isinstance(r["rrf_score"], float)


# ---------------------------------------------------------------------------
# TC-004 — rrf_merge: empty fts list → absent rank = k
# ---------------------------------------------------------------------------


def test_rrf_merge_empty_fts_list():
    """TC-004: FTS empty → absent FTS rank defaults to k; score = 1/(k+1) + 1/(k+k)."""
    row = _text_row()
    results = rrf_merge([row], [])
    assert len(results) == 1
    expected = 1.0 / (_K + 1) + 1.0 / (_K + _K)
    assert abs(results[0]["rrf_score"] - expected) < 1e-9


# ---------------------------------------------------------------------------
# TC-005 — rrf_merge: empty vector list
# ---------------------------------------------------------------------------


def test_rrf_merge_empty_vector_list():
    """TC-005: Vector empty → FTS-only scoring."""
    row = _text_row()
    results = rrf_merge([], [row])
    assert len(results) == 1
    expected = 1.0 / (_K + _K) + 1.0 / (_K + 1)
    assert abs(results[0]["rrf_score"] - expected) < 1e-9


# ---------------------------------------------------------------------------
# TC-006 — rrf_merge: both empty
# ---------------------------------------------------------------------------


def test_rrf_merge_both_empty():
    """TC-006: Both empty lists → empty output, no error."""
    assert rrf_merge([], []) == []


# ---------------------------------------------------------------------------
# TC-007 — rrf_merge: custom k
# ---------------------------------------------------------------------------


def test_rrf_merge_custom_k():
    """TC-007: k=10 produces different (higher) scores than k=60."""
    row = _text_row()
    r60 = rrf_merge([row], [row], k=60)
    r10 = rrf_merge([row], [row], k=10)
    assert r10[0]["rrf_score"] > r60[0]["rrf_score"]


# ---------------------------------------------------------------------------
# TC-008 — fuse_modalities: assigns result_type
# ---------------------------------------------------------------------------


def test_fuse_modalities_assigns_result_type():
    """TC-008: Text entries get 'text', image entries get 'image'."""
    text = [_text_row("t1", "a.pdf", page=1)]
    imgs = [_image_row("/img/p2.png", "b.pdf", page=2)]
    fused = fuse_modalities(text, imgs)
    types = {r["result_type"] for r in fused}
    assert "text" in types
    assert "image" in types


# ---------------------------------------------------------------------------
# TC-009 — fuse_modalities: dedup keeps higher rrf_score
# ---------------------------------------------------------------------------


def test_fuse_modalities_dedup_keeps_higher_rrf_score():
    """TC-009: Two text entries with same (source_file, page_num) — higher wins."""
    low = {**_text_row("chunk A", "f.pdf", page=1), "rrf_score": 0.01}
    high = {**_text_row("chunk B", "f.pdf", page=1), "rrf_score": 0.05}
    fused = fuse_modalities([low, high], [])
    assert len(fused) == 1
    assert fused[0]["rrf_score"] == 0.05


# ---------------------------------------------------------------------------
# TC-010 — fuse_modalities: non-overlapping entries all retained
# ---------------------------------------------------------------------------


def test_fuse_modalities_no_overlap_keeps_all():
    """TC-010: No shared (source_file, page_num) → all entries in output."""
    text = [_text_row("t", "a.pdf", page=1), _text_row("t2", "b.pdf", page=1)]
    imgs = [_image_row("/p1.png", "c.pdf", page=1)]
    fused = fuse_modalities(text, imgs)
    assert len(fused) == 3


# ---------------------------------------------------------------------------
# TC-011 — fuse_modalities: sorted by relevance descending
# ---------------------------------------------------------------------------


def test_fuse_modalities_sorted_by_relevance_descending():
    """TC-011: Output is sorted with highest-relevance entry first."""
    r1 = {**_text_row("c1", "a.pdf", page=1), "rrf_score": 0.02}
    r2 = {**_text_row("c2", "b.pdf", page=2), "rrf_score": 0.08}
    fused = fuse_modalities([r1, r2], [])
    assert fused[0]["rrf_score"] == 0.08


# ---------------------------------------------------------------------------
# TC-012 — fuse_modalities: both empty
# ---------------------------------------------------------------------------


def test_fuse_modalities_empty_inputs():
    """TC-012: Both empty → empty output."""
    assert fuse_modalities([], []) == []


# ---------------------------------------------------------------------------
# TC-013 — fuse_modalities: text-only
# ---------------------------------------------------------------------------


def test_fuse_modalities_text_only():
    """TC-013: Empty images → all results tagged 'text'."""
    rows = [_text_row("t", f"{i}.pdf", page=i) for i in range(3)]
    fused = fuse_modalities(rows, [])
    assert all(r["result_type"] == "text" for r in fused)


# ---------------------------------------------------------------------------
# TC-014 — fuse_modalities: image cosine 0.1 beats text rrf_score 0.005
# ---------------------------------------------------------------------------


def test_fuse_modalities_image_cosine_vs_text_rrf_score():
    """TC-014: Image with cosine score=0.1 (relevance=0.9) outranks text rrf_score=0.005."""
    img = _image_row("/p.png", "img.pdf", page=1)   # relevance = 1 - 0.08 = 0.92
    txt = {**_text_row("t", "text.pdf", page=1), "rrf_score": 0.005}
    fused = fuse_modalities([txt], [img])
    assert fused[0]["result_type"] == "image"


# ---------------------------------------------------------------------------
# TC-015 — _fts_search_text: returns correctly shaped dicts
# ---------------------------------------------------------------------------


def test_fts_search_text_returns_rows():
    """TC-015: Mock cursor row tuple is mapped to a 7-key dict."""
    fts_row = ("chunk text", "report.pdf", 2, "IMPRESSION", "anatomy", "h1", 0.77)
    conn, _ = _make_conn(fetchall_values=[[fts_row]])
    results = _fts_search_text("fracture", ["anatomy"], top_k=5, conn=conn)

    assert len(results) == 1
    assert set(results[0].keys()) == {
        "chunk_text", "source_file", "page_num", "section",
        "folder_name", "file_hash", "score",
    }
    assert results[0]["chunk_text"] == "chunk text"
    assert results[0]["score"] == pytest.approx(0.77)


# ---------------------------------------------------------------------------
# TC-016 — _fts_search_text: DB exception → returns []
# ---------------------------------------------------------------------------


def test_fts_search_text_db_exception_returns_empty():
    """TC-016: cur.execute raising → returns [], exception not propagated."""
    conn, cur = _make_conn()
    cur.execute.side_effect = Exception("syntax error in FTS query")

    results = _fts_search_text("bad&&&query", ["anatomy"], top_k=5, conn=conn)
    assert results == []


# ---------------------------------------------------------------------------
# TC-017 — hybrid_search_text: rrf_score present; sliced to top_k
# ---------------------------------------------------------------------------


def test_hybrid_search_text_returns_rrf_scored_results():
    """TC-017: rrf_score on results; no more than top_k entries returned."""
    vec_row = _text_row("c1", "a.pdf")
    fts_row = _text_row("c1", "a.pdf")

    with patch("fusion.search_text", return_value=[vec_row]) as _mock_vec, \
         patch("fusion._fts_search_text", return_value=[fts_row]) as _mock_fts:
        results = hybrid_search_text("fracture", np.zeros(384), ["anatomy"], top_k=1)

    assert len(results) <= 1
    assert "rrf_score" in results[0]


# ---------------------------------------------------------------------------
# TC-018 — hybrid_search_text: FTS empty → vector-only degraded RRF
# ---------------------------------------------------------------------------


def test_hybrid_search_text_fts_empty_still_returns_vector():
    """TC-018: FTS returning [] → vector results still returned via degraded RRF."""
    vec_rows = [_text_row(f"c{i}", f"{i}.pdf") for i in range(3)]

    with patch("fusion.search_text", return_value=vec_rows), \
         patch("fusion._fts_search_text", return_value=[]):
        results = hybrid_search_text("query", np.zeros(384), ["anatomy"], top_k=3)

    assert len(results) == 3
    assert all("rrf_score" in r for r in results)


# ---------------------------------------------------------------------------
# TC-019 — search modality="text"
# ---------------------------------------------------------------------------


def test_search_text_modality_calls_hybrid_not_images():
    """TC-019: modality='text' → hybrid called; search_images NOT called."""
    fake_text = [_text_row()]

    with patch("fusion.hybrid_search_text", return_value=fake_text) as mock_h, \
         patch("fusion.search_images") as mock_img:
        results = search("query", np.zeros(384), ["anatomy"], modality="text")

    mock_h.assert_called_once()
    mock_img.assert_not_called()
    assert all(r["result_type"] == "text" for r in results)


# ---------------------------------------------------------------------------
# TC-020 — search modality="images"
# ---------------------------------------------------------------------------


def test_search_images_modality_calls_images_not_hybrid():
    """TC-020: modality='images' → search_images called; hybrid NOT called."""
    fake_imgs = [_image_row()]

    with patch("fusion.search_images", return_value=fake_imgs) as mock_img, \
         patch("fusion.hybrid_search_text") as mock_h:
        results = search(
            "query", np.zeros(384), ["anatomy"],
            modality="images",
            image_query_vec=np.zeros(512),
        )

    mock_img.assert_called_once()
    mock_h.assert_not_called()
    assert all(r["result_type"] == "image" for r in results)


# ---------------------------------------------------------------------------
# TC-021 — search modality="both"
# ---------------------------------------------------------------------------


def test_search_both_modality_fuses_results():
    """TC-021: modality='both' → both called; fuse_modalities output returned."""
    fake_text = [_text_row("t", "a.pdf", page=1)]
    fake_imgs = [_image_row("/p.png", "b.pdf", page=1)]

    with patch("fusion.hybrid_search_text", return_value=fake_text), \
         patch("fusion.search_images", return_value=fake_imgs):
        results = search(
            "query", np.zeros(384), ["anatomy"],
            modality="both",
            image_query_vec=np.zeros(512),
        )

    result_types = {r["result_type"] for r in results}
    assert "text" in result_types
    assert "image" in result_types


# ---------------------------------------------------------------------------
# TC-022 — search: invalid modality
# ---------------------------------------------------------------------------


def test_search_invalid_modality_raises():
    """TC-022: Unrecognised modality raises ValueError."""
    with pytest.raises(ValueError, match="modality"):
        search("q", np.zeros(384), ["anatomy"], modality="video")


# ---------------------------------------------------------------------------
# TC-023 — search: both/images without image_query_vec
# ---------------------------------------------------------------------------


def test_search_both_without_image_vec_raises():
    """TC-023: modality='both' with image_query_vec=None → ValueError."""
    with pytest.raises(ValueError, match="image_query_vec"):
        search("q", np.zeros(384), ["anatomy"], modality="both")


# ---------------------------------------------------------------------------
# TC-024 — search: use_hybrid=False calls search_text
# ---------------------------------------------------------------------------


def test_search_use_hybrid_false_calls_search_text():
    """TC-024: use_hybrid=False → search_text called; hybrid_search_text NOT called."""
    fake_text = [_text_row()]

    with patch("fusion.search_text", return_value=fake_text) as mock_st, \
         patch("fusion.hybrid_search_text") as mock_h:
        search("q", np.zeros(384), ["anatomy"], modality="text", use_hybrid=False)

    mock_st.assert_called_once()
    mock_h.assert_not_called()
