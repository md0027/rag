# Task: task_001_be_text_retriever

## Summary

Implement `backend/text_retriever.py` and `backend/image_retriever.py` (US_017).

Both modules expose a single public function each:

- `search_text(query_vec, folder_name=None, top_k=5, *, folder_names=None, database_url=None, conn=None) -> List[dict]`
- `search_images(query_vec, folder_name=None, top_k=3, *, folder_names=None, database_url=None, conn=None) -> List[dict]`

## Design

### Input normalisation

| Caller pattern | Internal resolution |
|----------------|---------------------|
| `search_text(v, "anatomy")` | `names = ["anatomy"]` |
| `search_text(v, folder_names=["a","b"])` | `names = ["a","b"]` |
| `search_text(v, folder_names=["a"])` | `names = ["a"]` — same UNION path |

### SQL Strategy (AC-1 / AC-3)

All calls use a UNION ALL subquery wrapper:

```sql
SELECT <cols>, score
FROM (
    SELECT <cols>, (embedding <=> %s::vector) AS score FROM "folder_a_text_vectors"
    UNION ALL
    SELECT <cols>, (embedding <=> %s::vector) AS score FROM "folder_b_text_vectors"
) AS _combined
ORDER BY score ASC
LIMIT %s
```

For a single folder the UNION ALL becomes a single subquery (no UNION keyword) — valid SQL that PostgreSQL optimises away.

### SQL Injection Prevention

All table names are routed through `pgvector_store.sanitize_folder_name()` (strict `[a-z0-9_]` regex) then wrapped with `psycopg2.sql.Identifier` (double-quote quoting). No user strings appear in raw SQL.

### Table Existence Check (edge case)

Before executing the search, each table name is checked via:

```sql
SELECT 1 FROM information_schema.tables
WHERE table_schema = 'public' AND table_name = %s;
```

If not found → `ValueError("Table {table} not found")`.

### Dimension Validation

- text: enforces 384-dimensional input
- image: enforces 512-dimensional input
- Raised before any DB connection: `ValueError("Query vector dimension mismatch: expected N, got M")`

### Return Schemas

**text** `(chunk_text, source_file, page_num, section, folder_name, file_hash, score)`
**image** `(image_path, source_file, page_num, folder_name, score)`

### Testability

Both functions accept an optional `conn` parameter. Passing a mock connection bypasses `psycopg2.connect` entirely — no real database required in tests.

## AC Traceability

| AC | Implementation |
|----|----------------|
| AC-1 | `search_text` single-folder path |
| AC-2 | `search_images` single-folder path |
| AC-3 | `search_text` UNION ALL over `folder_names` list |
| AC-4 | `search_images` UNION ALL over `folder_names` list |
| AC-5 | No `WHERE score < threshold` clause — all rows returned |
| AC-6 | Dynamic table naming via `sanitize_folder_name`; HNSW index created by US_008 ensures ≤500ms |

## Files Created

- `backend/text_retriever.py`
- `backend/image_retriever.py`

## No New Dependencies

psycopg2-binary, pgvector, numpy already in `requirements.txt`.
