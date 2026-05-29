# Test Plan — test_plan_be_folder_scanner_and_parsers

## Requirement Reference

- User Story: us_010
- Task: task_001_be_folder_scanner_and_parsers
- Modules Under Test: `backend/folder_scanner.py`, `backend/docx_parser.py`, `backend/text_reader.py`
- Test Files:
  - `backend/tests/test_folder_scanner.py`
  - `backend/tests/test_docx_parser.py`
  - `backend/tests/test_text_reader.py`

## Scope

Unit tests for all public functions.  Tests use real temporary file-system
paths (`pytest`'s `tmp_path`), real `.docx` files created via python-docx, and
binary files for encoding edge cases.  `unittest.mock.patch` used only for the
exception-propagation test in `docx_parser`.

## Test Environment

| Tool | Version |
|------|---------|
| pytest | 8.3.0 |
| python-docx | 1.1.0 (test fixture creates real .docx) |
| unittest.mock | stdlib |
| tmp_path | pytest built-in fixture |

---

## Test Cases

### folder_scanner — scan_folder

| ID | Test Name | Input / Setup | Expected | AC/Edge |
|----|-----------|---------------|----------|---------|
| TC-001 | discovers_pdf_docx_txt_files | Flat folder with report.pdf, notes.docx, readme.txt | All 3 paths returned | AC-1 |
| TC-002 | skips_unsupported_extensions | Folder with report.pdf, image.jpg, deck.pptx | Only report.pdf returned | AC-2 |
| TC-003 | discovers_files_in_subdirectories | Nested: root/sub1/sub2/deep.pdf, root/top.txt | Both paths returned | AC-1 |
| TC-004 | returns_empty_list_for_empty_folder | Empty folder | `[]` | Edge |
| TC-005 | raises_file_not_found_for_missing_path | Non-existent path | `FileNotFoundError` | AC-6 |
| TC-006 | raises_value_error_for_file_path | Path to a file, not dir | `ValueError` | AC-6 |
| TC-007 | returns_sorted_paths | Folder with c.pdf, a.txt, b.docx | Sorted by path | Determinism |

### docx_parser — parse_docx / ParagraphRecord

| ID | Test Name | Input / Setup | Expected | AC/Edge |
|----|-----------|---------------|----------|---------|
| TC-008 | extracts_paragraph_text | .docx with 3 known paragraphs | `[r.text for r in records]` matches texts | AC-3 |
| TC-009 | assigns_sequential_zero_based_indices | Same .docx | `[r.paragraph_index for r in records]` == `[0, 1, 2, ...]` | AC-3 |
| TC-010 | raises_file_not_found_for_missing_file | Non-existent path | `FileNotFoundError` | AC-6 |
| TC-011 | propagates_docx_exceptions | Mock `docx.Document` → raises `Exception` | `Exception` propagates | Edge |
| TC-012 | paragraph_record_is_dataclass | Create `ParagraphRecord(0, "text")` | `.paragraph_index==0`, `.text=="text"` | Structure |

### text_reader — read_text_file

| ID | Test Name | Input / Setup | Expected | AC/Edge |
|----|-----------|---------------|----------|---------|
| TC-013 | reads_utf8_content_correctly | UTF-8 .txt file | Returns full string | AC-4 |
| TC-014 | returns_empty_string_for_zero_byte_file | Empty file (0 bytes) | `""` | Edge |
| TC-015 | raises_file_not_found_for_missing_file | Non-existent path | `FileNotFoundError` | AC-6 |
| TC-016 | logs_warning_on_encoding_error | File with non-UTF-8 bytes (`\xff`) | `caplog` contains WARNING | AC-5 |
| TC-017 | returns_content_with_replacement_chars | Same invalid file | Returns string (non-empty; contains replacement) | AC-5 |

## Total: 17 test cases

## Test Design Notes

- **TC-001..TC-007**: Use `tmp_path` to create real directories and files (no mocking).
- **TC-008..TC-009**: Create a real `.docx` with python-docx in the test; check text by content.
  Since `docx.Document()` may add default paragraphs, filter to records with non-empty text for assertion.
- **TC-011**: `unittest.mock.patch("docx_parser.docx.Document", side_effect=Exception("bad zip"))` — verify exception propagates.
- **TC-016..TC-017**: Write `b"Hello \xff World"` via `write_bytes` to create non-UTF-8 file; use `caplog.at_level(logging.WARNING, logger="text_reader")`.
- **TC-007**: Create files in reverse alphabetical order; assert result is sorted.
