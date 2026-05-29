# Test Plan — test_plan_be_fusion (US_018)

## Test File

`backend/tests/test_fusion.py`

## Test Strategy

- `rrf_merge` and `fuse_modalities` are pure Python — tested directly, no mocking needed.
- `_fts_search_text` needs a mock psycopg2 cursor — tested by injecting `conn=mock_conn`.
- `hybrid_search_text` inner calls (`search_text`, `_fts_search_text`) are patched via `unittest.mock.patch` at the `fusion` module level.
- `search` routing is tested by patching `fusion.hybrid_search_text`, `fusion.search_text`, and `fusion.search_images`.

---

## Test Cases

### `rrf_merge` (pure Python)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-001 | `test_rrf_merge_shared_candidate_combines_ranks` | A candidate present in both lists gets `1/(k+1) + 1/(k+1)`; candidate only in vector list gets `1/(k+1) + 1/(k+k)`. |
| TC-002 | `test_rrf_merge_sorted_descending` | Output is ordered by descending `rrf_score`. |
| TC-003 | `test_rrf_merge_rrf_score_field_present` | All returned dicts have `rrf_score` populated. |
| TC-004 | `test_rrf_merge_empty_fts_list` | With empty `fts_results`, all candidates' FTS rank defaults to k; scores are `1/(k+rank) + 1/(k+k)`. |
| TC-005 | `test_rrf_merge_empty_vector_list` | With empty `vector_results`, FTS-only scoring. |
| TC-006 | `test_rrf_merge_both_empty` | Returns `[]` without error. |
| TC-007 | `test_rrf_merge_custom_k` | `k=10` changes the score magnitudes accordingly. |

### `fuse_modalities` (pure Python)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-008 | `test_fuse_modalities_assigns_result_type` | text entries get `result_type="text"`, image entries get `result_type="image"`. |
| TC-009 | `test_fuse_modalities_dedup_keeps_higher_score` | Two entries with same `(source_file, page_num)` — higher `rrf_score` entry wins. |
| TC-010 | `test_fuse_modalities_no_overlap_keeps_all` | Non-overlapping entries are all retained. |
| TC-011 | `test_fuse_modalities_sorted_by_relevance` | Output sorted by descending `_get_relevance_score`. |
| TC-012 | `test_fuse_modalities_empty_inputs` | Both empty → `[]`. |
| TC-013 | `test_fuse_modalities_text_only` | Empty images → text-only output, all tagged `"text"`. |
| TC-014 | `test_fuse_modalities_cosine_score_vs_rrf_score` | Image entry (cosine `score=0.1`, relevance=0.9) outranks text entry with `rrf_score=0.005`. |

### `_fts_search_text` (mock conn)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-015 | `test_fts_search_text_returns_rows` | Returns dicts with all 7 keys from mock cursor rows. |
| TC-016 | `test_fts_search_text_db_exception_returns_empty` | `cur.execute` raising `Exception` → returns `[]`, no re-raise. |

### `hybrid_search_text` (patched inner functions)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-017 | `test_hybrid_search_text_calls_rrf_merge` | `rrf_score` is present on returned dicts; result is top-k sliced. |
| TC-018 | `test_hybrid_search_text_fts_empty_still_returns_vector` | With FTS returning `[]`, results are still returned from the vector leg (degraded RRF). |

### `search` — modality routing (patched)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-019 | `test_search_text_modality_only_calls_hybrid` | `hybrid_search_text` called; `search_images` NOT called; results have `result_type="text"`. |
| TC-020 | `test_search_images_modality_only_calls_images` | `search_images` called; `hybrid_search_text` NOT called; results have `result_type="image"`. |
| TC-021 | `test_search_both_modality_calls_fuse` | Both `hybrid_search_text` and `search_images` called; `fuse_modalities` output returned. |
| TC-022 | `test_search_invalid_modality_raises` | `modality="video"` → `ValueError`. |
| TC-023 | `test_search_both_without_image_vec_raises` | `modality="both"` with `image_query_vec=None` → `ValueError`. |
| TC-024 | `test_search_use_hybrid_false_calls_search_text` | `use_hybrid=False` → `search_text` called (not `hybrid_search_text`). |

---

## Notes

- numpy arrays are created inline as `np.zeros(384)` / `np.zeros(512)` — no ML models required.
- `rrf_merge` and `fuse_modalities` are tested purely with dict literals — zero dependencies.
