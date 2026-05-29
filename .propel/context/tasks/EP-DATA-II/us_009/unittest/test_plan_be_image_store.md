# Test Plan — test_plan_be_image_store

## Requirement Reference

- User Story: us_009
- Task: task_001_be_image_store
- Module Under Test: `backend/image_store.py`
- Test File: `backend/tests/test_image_store.py`

## Scope

Unit tests for all five public functions in `backend/image_store.py`.  No
external services or databases required — tests use real temporary files
(`pytest`'s `tmp_path`) for I/O functions and mock `builtins.open` for the
OSError propagation case.

## Test Environment

| Tool | Version |
|------|---------|
| pytest | 8.3.0 |
| pytest-asyncio | 0.24.0 (not used — no async code) |
| unittest.mock | stdlib |
| tmp_path | pytest built-in fixture |

## Test Cases

### sanitise_filename_component

| ID | Name | Input | Expected | AC/Edge |
|----|------|-------|----------|---------|
| TC-001 | pure_alphanumeric_unchanged | `"radiologyReport2024"` | `"radiologyReport2024"` | Edge — no-op |
| TC-002 | special_chars_replaced_with_underscore | `"CT Scan (2024)"` | `"CT_Scan_2024"` | Edge — spaces/parens |
| TC-003 | consecutive_specials_collapsed | `"report---v2...final"` | `"report_v2_final"` | Edge — collapse |
| TC-004 | leading_trailing_underscores_stripped | `"__report__"` | `"report"` | Edge — strip |
| TC-005 | all_symbol_input_returns_unknown | `"???"` | `"unknown"` | Edge — fallback |

### derive_image_filename

| ID | Name | Input | Expected | AC/Edge |
|----|------|-------|----------|---------|
| TC-006 | base_pattern_no_img_idx | `source_file="/scans/report.pdf"`, `page_num=5`, `img_idx=0` | `"report_page5.png"` | AC-3 |
| TC-007 | multi_image_suffix_for_idx_gt_zero | `source_file="/scans/report.pdf"`, `page_num=3`, `img_idx=2` | `"report_page3_img2.png"` | Edge — multi-image |
| TC-008 | sanitises_source_file_stem | `source_file="/data/CT Scan (2024).pdf"`, `page_num=1` | `"CT_Scan_2024_page1.png"` | Edge — special chars |

### derive_image_path

| ID | Name | Input | Expected | AC/Edge |
|----|------|-------|----------|---------|
| TC-009 | full_path_structure | `folder_name="radiology"`, `source_file="report.pdf"`, `page_num=2`, `base_dir="/out"` | `"/out/radiology/report_page2.png"` (OS-normalised) | AC-1 |
| TC-010 | sanitises_folder_name_in_path | `folder_name="Chest X-Ray"`, `source_file="scan.pdf"`, `page_num=1`, `base_dir="/out"` | `"/out/Chest_X_Ray/scan_page1.png"` (OS-normalised) | Edge — folder special chars |

### save_extracted_image

| ID | Name | Description | AC/Edge |
|----|------|-------------|---------|
| TC-011 | creates_file_at_derived_path | Call `save_extracted_image`; assert file exists at derived path with correct bytes | AC-1 |
| TC-012 | auto_creates_directory | No directory pre-exists; after call the directory must exist | AC-2 |
| TC-013 | returns_correct_path_string | Return value matches `derive_image_path(...)` for same args | AC-3 |
| TC-014 | warns_on_existing_file | Write once, write again; second call emits `logging.WARNING` | Edge — collision |
| TC-015 | oserror_propagates_on_write_failure | Mock `builtins.open` → `OSError`; assert `OSError` raised | Edge — disk full |

### delete_folder_images

| ID | Name | Description | AC/Edge |
|----|------|-------------|---------|
| TC-016 | removes_directory_and_contents | Populate folder; call delete; assert dir no longer exists | AC-4 |
| TC-017 | noop_when_directory_absent | Call on non-existent folder; assert no exception raised | Edge — no-op |

## Total: 17 test cases

## Test Design Notes

- TC-001..TC-015: pytest parametrize not used — each test is a standalone function for
  clear failure messages.
- TC-009/TC-010: Use `os.path.join` to build expected path so the assertion is
  OS-portable (forward vs. back slashes on Windows).
- TC-011..TC-014: Use `tmp_path` as `base_dir`; no file-system cleanup needed.
- TC-015: `unittest.mock.patch("builtins.open", side_effect=OSError("disk full"))`;
  pre-create the target directory so `os.makedirs` succeeds and only the `open` fails.
- TC-014: Use `caplog` fixture with `logging.WARNING` level to capture the warning.
