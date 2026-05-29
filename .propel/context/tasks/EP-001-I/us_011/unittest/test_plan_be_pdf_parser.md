# Test Plan — test_plan_be_pdf_parser

## Requirement Reference

- User Story: us_011
- Task: task_001_be_pdf_parser
- Module Under Test: `backend/pdf_parser.py`
- Test File: `backend/tests/test_pdf_parser.py`

## Scope

Unit tests for `PageRecord`, `parse_pdf`, and the OCR path.  Real PDFs are
created in-process with `fitz` in `tmp_path`.  All pytesseract calls are
mocked via `unittest.mock.patch` so tests pass without Tesseract installed.
`fitz.open` exceptions are tested by patching `pdf_parser.fitz.open`.

## Test Environment

| Tool | Version |
|------|---------|
| pytest | 8.3.0 |
| fitz (PyMuPDF) | 1.24.0 (creates real PDFs in fixtures) |
| pytesseract | 0.3.13 (mocked) |
| unittest.mock | stdlib |
| tmp_path | pytest built-in fixture |

---

## Test Cases

### PageRecord

| ID | Test Name | Description | AC/Edge |
|----|-----------|-------------|---------|
| TC-001 | `page_record_stores_attributes` | `PageRecord(1, "text", False)` → correct attrs | Structure |

### parse_pdf — digital pages (no OCR)

| ID | Test Name | Description | AC/Edge |
|----|-----------|-------------|---------|
| TC-002 | `extracts_text_from_single_page_pdf` | 1-page PDF with selectable text → text in record | AC-1 |
| TC-003 | `returns_one_based_page_numbers` | 2-page PDF → `page_num` values are 1 and 2 | AC-1 |
| TC-004 | `multipage_pdf_preserves_page_order` | 3-page PDF → records in order `[1, 2, 3]` | AC-4 |
| TC-005 | `selectable_text_sets_ocr_used_false` | Page with sufficient text → `ocr_used=False` | AC-2 |

### parse_pdf — OCR path

| ID | Test Name | Description | AC/Edge |
|----|-----------|-------------|---------|
| TC-006 | `blank_page_triggers_ocr` | Blank page (no text) → `ocr_used=True`; mock `_run_ocr` | AC-2 |
| TC-007 | `ocr_result_stored_in_record_text` | Mock `_run_ocr` → `("ocr text", 80.0)` → record text matches | AC-3 |
| TC-008 | `ocr_confidence_logged_at_debug` | `caplog` at DEBUG; assert `[OCR] page=1 confidence=80.0` in messages | AC-3 |
| TC-009 | `low_ocr_confidence_logs_warning` | Mock confidence=15.0 → WARNING log contains confidence | Edge |

### parse_pdf — Tesseract absent

| ID | Test Name | Description | AC/Edge |
|----|-----------|-------------|---------|
| TC-010 | `tesseract_not_found_logs_error` | `_run_ocr` raises `TesseractNotFoundError` → ERROR in caplog | Edge |
| TC-011 | `tesseract_not_found_adds_empty_record` | Same → record appended with `text=""`, `ocr_used=True` | Edge |
| TC-012 | `tesseract_not_found_continues_next_page` | 2-page PDF (blank, blank) → both records returned | Edge |

### parse_pdf — error handling

| ID | Test Name | Description | AC/Edge |
|----|-----------|-------------|---------|
| TC-013 | `raises_file_not_found_for_missing_pdf` | Non-existent path → `FileNotFoundError` with message | AC-5 |
| TC-014 | `fitz_exceptions_propagate_for_corrupt_pdf` | Patch `fitz.open` to raise `RuntimeError` → propagates | AC-5 |
| TC-015 | `empty_pdf_returns_empty_list` | 0-page PDF → `[]` | Edge |

### parse_pdf — mixed content

| ID | Test Name | Description | AC/Edge |
|----|-----------|-------------|---------|
| TC-016 | `mixed_pdf_correct_ocr_used_flags` | Page 1: text, Page 2: blank → `[False, True]` | AC-2 |

## Total: 16 test cases

## Test Design Notes

- **Real PDFs**: `_make_pdf(tmp_path, pages)` helper creates PDFs using `fitz`; empty string → blank page.
- **OCR mocking**: All tests that enter the OCR path patch `pdf_parser._run_ocr` to return a fixed `(text, confidence)` tuple, or raise `TesseractNotFoundError`.
- **TC-008**: `caplog.at_level(logging.DEBUG, logger="pdf_parser")` — assert format string matches exactly.
- **TC-014**: Create a dummy file at the path (so existence check passes), then patch `pdf_parser.fitz.open` to raise `RuntimeError`.
- **Tesseract imports**: `pytesseract.TesseractNotFoundError` imported in the test for use as `side_effect`; Tesseract binary not required.
