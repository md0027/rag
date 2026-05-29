# Implementation Analysis — task_001_be_text_retriever (US_017)

## Completeness vs Acceptance Criteria

| AC   | Status | Notes |
|------|--------|-------|
| AC-1 | ✅ | `search_text(query_vec, folder_name="x", top_k=5)` — single-folder path resolved to `names=["x"]`, UNION over one table. |
| AC-2 | ✅ | `search_images(query_vec, folder_name="x", top_k=3)` — same pattern for image tables. |
| AC-3 | ✅ | `search_text(query_vec, folder_names=["a","b"])` — two subqueries joined with `UNION ALL`, globally ordered by score. |
| AC-4 | ✅ | `search_images(query_vec, folder_names=["a","b"])` — identical pattern for `_image_vectors` tables. |
| AC-5 | ✅ | No `WHERE score < threshold` clause anywhere. `ORDER BY score ASC LIMIT %s` only. |
| AC-6 | ✅ | Dynamic table naming via `sanitize_folder_name` + `sql.Identifier`; HNSW index from US_008 provides ≤500ms. |

## Edge Cases

| Edge case | Handling |
|-----------|----------|
| Table not found | `SELECT 1 FROM information_schema.tables WHERE table_name = %s` before search; `ValueError("Table {tname} not found")` if absent. |
| Empty table | `fetchall()` returns `[]`; function returns `[]` — no error. |
| `top_k` > row count | `LIMIT %s` returns all available rows without padding. |
| Wrong dimension | Pre-query `ravel().shape[0] != DIM` check raises `ValueError` immediately. |
| `psycopg2.errors.DataError` (vector dim) | Caught and re-raised as `ValueError` with human-readable message. |
| SQL injection via folder name | `sanitize_folder_name` enforces `[a-z0-9_]` and then `sql.Identifier` double-quotes the result. |
| Single item in `folder_names` list | Uses the same UNION path — produces a single-subquery wrapper, which is valid SQL. |

## Design Decisions

- **UNION ALL wrapper for all cases**: avoids branching between single/multi-folder paths; PostgreSQL optimises away the trivial subquery for single-table cases.
- **`conn` parameter**: makes both functions testable without a real database — pass `conn=mock_conn` in tests.
- **`register_vector(conn)`**: called in `_connect` so pgvector type adapter is ready for both reads and writes on the same connection.
- **Column-index mapping** (not `DictCursor`): simpler mock setup in tests; explicit column order documented in SELECT list.
- **`np.asarray(..., dtype=float32).ravel()`**: normalises any compatible input (list, 2D array) to a flat float32 array before validation.

## No Security Issues

- All SQL identifiers pass through `sanitize_folder_name` + `psycopg2.sql.Identifier`.
- All value parameters use `%s` placeholders.
- No raw f-string SQL interpolation.
