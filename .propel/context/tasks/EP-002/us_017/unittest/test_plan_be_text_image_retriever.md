# Test Plan — test_plan_be_text_image_retriever (US_017)

## Test File

`backend/tests/test_text_retriever.py`
`backend/tests/test_image_retriever.py`

## Test Strategy

Both retrievers accept a `conn` parameter. All tests pass `conn=mock_conn` (a `MagicMock`),
completely bypassing `psycopg2.connect`. The mock cursor's `fetchone()` simulates
`information_schema` table-existence checks, and `fetchall()` returns test row tuples.

No real database, no Docker, no network required.

---

## Fixtures (shared across both files)

| Fixture | Description |
|---------|-------------|
| `mock_conn` | `MagicMock()` with `cursor()` context-manager wired to `mock_cur` |
| `mock_cur` | `MagicMock()` with `fetchone.return_value=(1,)` (table exists) and `fetchall.return_value` set per test |
| `text_vec` | `np.zeros(384, dtype=np.float32)` |
| `image_vec` | `np.zeros(512, dtype=np.float32)` |

---

## test_text_retriever.py — Test Cases

### Happy path

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-001 | `test_search_text_single_folder_returns_rows` | Returns list of dicts with all 7 required keys for `folder_name="anatomy"`. |
| TC-002 | `test_search_text_score_is_float` | Each result's `score` field is a Python `float`. |
| TC-003 | `test_search_text_default_top_k_passed_to_sql` | The last parameter passed to `cur.execute` is 5 (default top_k). |
| TC-004 | `test_search_text_custom_top_k` | Custom `top_k=2` appears as the final parameter. |
| TC-005 | `test_search_text_cross_folder_union` | With `folder_names=["a","b"]`, the compiled SQL string contains `UNION ALL`. |
| TC-006 | `test_search_text_single_folder_names_list` | `folder_names=["anatomy"]` returns same result as `folder_name="anatomy"`. |
| TC-007 | `test_search_text_empty_table_returns_empty_list` | `fetchall.return_value=[]` → function returns `[]`. |
| TC-008 | `test_search_text_top_k_larger_than_rows` | `fetchall` returning 3 rows with `top_k=5` returns all 3 (no padding). |

### Error / edge cases

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-009 | `test_search_text_no_folder_raises` | Neither `folder_name` nor `folder_names` → `ValueError`. |
| TC-010 | `test_search_text_empty_folder_names_raises` | `folder_names=[]` → `ValueError`. |
| TC-011 | `test_search_text_wrong_dimension_raises` | 512-dim vector → `ValueError("dimension mismatch: expected 384, got 512")`. |
| TC-012 | `test_search_text_table_not_found_raises` | `fetchone.return_value=None` → `ValueError("Table anatomy_text_vectors not found")`. |
| TC-013 | `test_search_text_table_name_sanitized` | Folder name `"My Folder"` sanitizes to `my_folder` in the SQL call args. |

---

## test_image_retriever.py — Test Cases

### Happy path

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-014 | `test_search_images_single_folder_returns_rows` | Returns list of dicts with all 5 required keys for `folder_name="radiology"`. |
| TC-015 | `test_search_images_score_is_float` | Each result's `score` field is a Python `float`. |
| TC-016 | `test_search_images_default_top_k_is_3` | The last parameter to `cur.execute` is 3 (default top_k). |
| TC-017 | `test_search_images_cross_folder_union` | With `folder_names=["a","b"]`, compiled SQL contains `UNION ALL`. |
| TC-018 | `test_search_images_empty_table_returns_empty_list` | `fetchall.return_value=[]` → `[]`. |

### Error / edge cases

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-019 | `test_search_images_no_folder_raises` | Neither argument → `ValueError`. |
| TC-020 | `test_search_images_wrong_dimension_raises` | 384-dim vector → `ValueError("expected 512, got 384")`. |
| TC-021 | `test_search_images_table_not_found_raises` | `fetchone=None` → `ValueError("Table … not found")`. |
| TC-022 | `test_search_images_2d_array_input` | 2D `(1,512)` array is accepted and flattened correctly. |

---

## Notes

- SQL is inspected via `mock_cur.execute.call_args` — the first positional arg is the psycopg2 `sql.Composed` object; calling `.as_string(mock_conn)` or converting to `str()` exposes the rendered SQL for `assertIn("UNION ALL", ...)`.
- `fetchone` is called once per table (table-existence check) before `fetchall` — mock returns `(1,)` for every `fetchone()` call unless overridden per-test.
