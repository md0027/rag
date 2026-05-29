# Implementation Analysis — task_001_be_fusion (US_018)

## Completeness vs Acceptance Criteria

| AC | Status | Notes |
|----|--------|-------|
| AC-1 | ✅ | `hybrid_search_text` calls `search_text` (vector) + `_fts_search_text` (FTS via GIN + `plainto_tsquery`) then merges with `rrf_merge`. |
| AC-2 | ✅ | `rrf_merge` computes `1/(k+rank_vector) + 1/(k+rank_fts)`; absent rank defaults to `k`; sorted descending by `rrf_score`; field populated on all entries. |
| AC-3 | ✅ | `fuse_modalities` tags `result_type`, deduplicates by `(source_file, page_num)` keeping higher `_get_relevance_score`, sorts descending. |
| AC-4 | ✅ | `search(modality="text")` only executes text leg; image search not called; `result_type="text"` set. |
| AC-5 | ✅ | `search(modality="images")` only executes image leg; text search not called; `result_type="image"` set. |
| AC-6 | ✅ | `search(modality="both")` runs both legs; delegates to `fuse_modalities`. |

## Edge Cases

| Edge case | Handling |
|-----------|----------|
| FTS no results | `rrf_merge` receives empty `fts_results`; all candidates' FTS rank defaults to `k`; vector-only scoring continues. |
| Both legs empty | `all_candidates` is empty; `rrf_merge` returns `[]`; `fuse_modalities` returns `[]`. |
| FTS exception | `except Exception` in `_fts_search_text` logs WARNING, calls `conn.rollback()`, returns `[]`. Connection stays usable for further queries. |
| Non-ASCII terms | `plainto_tsquery` normalises input — special chars silently stripped by PostgreSQL tokeniser. |
| SQL injection via query string | Query string passed as `%s` parameter to `plainto_tsquery`; never interpolated. |
| `modality="images"` without `image_query_vec` | `ValueError` raised before any DB call. |
| Deduplication — all same (source_file, page_num) | `seen` dict retains only the single highest-scoring entry; output may be shorter than `top_k`. |

## Design Decisions

- **`plainto_tsquery` over `to_tsquery`**: handles arbitrary user text without syntax errors; satisfies the "non-ASCII" and "malformed tsquery" edge cases uniformly.
- **Candidate pool `top_k * 3`** in `hybrid_search_text`: gives RRF a wider candidate base, improving recall at the cost of slightly more DB work. Still bounded by `top_k * 3 * N_folders` rows.
- **`_get_relevance_score`**: unified higher-is-better metric allows `fuse_modalities` to compare `rrf_score` (text) against `1 - cosine_score` (images) without requiring callers to normalise.
- **`conn` injectable in all DB-touching functions**: enables unit testing without a live database.

## No Security Issues

- All SQL identifiers: `sanitize_folder_name` + `sql.Identifier`.
- All value parameters: `%s` placeholders.
- No raw f-string SQL.
