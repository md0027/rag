# Test Implementation Analysis — test_plan_be_fusion (US_018)

## Coverage vs Test Plan

| TC | Name | Status |
|----|------|--------|
| TC-001 | `test_rrf_merge_shared_candidate_combines_ranks` | ✅ |
| TC-002 | `test_rrf_merge_sorted_descending` | ✅ |
| TC-003 | `test_rrf_merge_rrf_score_field_present` | ✅ |
| TC-004 | `test_rrf_merge_empty_fts_list` | ✅ |
| TC-005 | `test_rrf_merge_empty_vector_list` | ✅ |
| TC-006 | `test_rrf_merge_both_empty` | ✅ |
| TC-007 | `test_rrf_merge_custom_k` | ✅ |
| TC-008 | `test_fuse_modalities_assigns_result_type` | ✅ |
| TC-009 | `test_fuse_modalities_dedup_keeps_higher_rrf_score` | ✅ |
| TC-010 | `test_fuse_modalities_no_overlap_keeps_all` | ✅ |
| TC-011 | `test_fuse_modalities_sorted_by_relevance_descending` | ✅ |
| TC-012 | `test_fuse_modalities_empty_inputs` | ✅ |
| TC-013 | `test_fuse_modalities_text_only` | ✅ |
| TC-014 | `test_fuse_modalities_image_cosine_vs_text_rrf_score` | ✅ |
| TC-015 | `test_fts_search_text_returns_rows` | ✅ |
| TC-016 | `test_fts_search_text_db_exception_returns_empty` | ✅ |
| TC-017 | `test_hybrid_search_text_returns_rrf_scored_results` | ✅ |
| TC-018 | `test_hybrid_search_text_fts_empty_still_returns_vector` | ✅ |
| TC-019 | `test_search_text_modality_calls_hybrid_not_images` | ✅ |
| TC-020 | `test_search_images_modality_calls_images_not_hybrid` | ✅ |
| TC-021 | `test_search_both_modality_fuses_results` | ✅ |
| TC-022 | `test_search_invalid_modality_raises` | ✅ |
| TC-023 | `test_search_both_without_image_vec_raises` | ✅ |
| TC-024 | `test_search_use_hybrid_false_calls_search_text` | ✅ |

## Test Quality Notes

- **No live dependencies**: All 24 tests run without a real PostgreSQL server, without ML models, and without loading `sentence-transformers` or `open-clip-torch`. `sys.path.insert` is used to import `fusion` directly from `backend/`.
- **Pure-function tests (TC-001–TC-014)**: `rrf_merge` and `fuse_modalities` tested with plain dict literals — isolated, deterministic, and fast.
- **Mock conn injection (TC-015–TC-016)**: `_fts_search_text` tested with a `MagicMock` connection; no patching of `psycopg2.connect` required because `conn` is injectable.
- **Module-level patching (TC-017–TC-024)**: `patch("fusion.search_text")`, `patch("fusion._fts_search_text")`, `patch("fusion.search_images")`, `patch("fusion.hybrid_search_text")` — verifies routing logic without any DB or ML calls.
- **Exception fallback (TC-016)**: Confirms that `_fts_search_text` swallows `Exception` and returns `[]` rather than propagating — matches the try/except design in `fusion.py`.
- **Absent rank default (TC-004, TC-005)**: Explicitly verifies the k-default absent-rank maths against expected float values to within 1e-9 tolerance.
