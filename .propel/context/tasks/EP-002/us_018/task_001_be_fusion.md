# Task: task_001_be_fusion

## Summary

Implement `backend/fusion.py` — the hybrid search engine, RRF fusion, and modality-filter pipeline (US_018).

## Public API

| Function | AC |
|----------|----|
| `hybrid_search_text(query, query_vec, folder_names, top_k=5, *, conn, ...)` | AC-1 |
| `rrf_merge(vector_results, fts_results, k=60)` | AC-2 |
| `fuse_modalities(text_results, image_results)` | AC-3 |
| `search(query, text_query_vec, folder_names, top_k=5, modality="both", *, image_query_vec, ...)` | AC-4 / AC-5 / AC-6 |

## Design

### `hybrid_search_text` (AC-1)

1. Calls `search_text(query_vec, folder_names=..., top_k=candidate_k, conn=conn)` for the vector leg.
2. Calls private `_fts_search_text(query, folder_names, candidate_k, conn)` which builds a UNION ALL SQL of `ts_rank + plainto_tsquery` against each `{folder}_text_vectors` GIN index. FTS failures are caught; the function falls back to `[]` (edge case — malformed/empty queries).
3. Merges both lists with `rrf_merge` and returns the top `top_k` results.

### `rrf_merge` (AC-2)

- Candidate identity key: `(source_file, chunk_text)`.
- RRF score: `1/(k + rank_vector) + 1/(k + rank_fts)`. Absent rank defaults to `k` (=60) per spec.
- Returns all candidates sorted by descending `rrf_score`, with `rrf_score` populated on each dict.

### `fuse_modalities` (AC-3)

- Assigns `result_type="text"` / `"image"`.
- Deduplicates by `(source_file, page_num)`, retaining the entry with the higher relevance score.
- Relevance score helper `_get_relevance_score`: prefers `rrf_score`; falls back to `1.0 - score` (converts cosine distance to similarity).
- Returns sorted by descending relevance.

### `search` (AC-4/5/6)

| modality | text search called | image search called | return |
|----------|--------------------|---------------------|--------|
| `"text"` | ✅ (hybrid or vector) | ✗ | text results with `result_type="text"` |
| `"images"` | ✗ | ✅ | image results with `result_type="image"` |
| `"both"` | ✅ | ✅ | `fuse_modalities(text, image)` |

### Edge Cases

- FTS no results → RRF degenerates to vector-only (FTS ranks default to k).
- Both legs empty → `rrf_merge` returns `[]`.
- Rollback issued on the connection after any FTS exception to prevent `InFailedSqlTransaction`.
- `modality="images"` or `"both"` without `image_query_vec` → `ValueError`.

## Files Created

- `backend/fusion.py`

## No New Dependencies

psycopg2-binary, pgvector, numpy already in `requirements.txt`.
