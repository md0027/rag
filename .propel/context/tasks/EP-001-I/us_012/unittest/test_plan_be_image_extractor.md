# Test Plan — test_plan_be_image_extractor

## Requirement Reference

- User Story: us_012
- Task: task_001_be_image_extractor
- Module Under Test: `backend/image_extractor.py`
- Test File: `backend/tests/test_image_extractor.py`

## Scope

Unit tests for `ImageExtractionRecord` and `extract_images_from_pdf`.  Real PDFs
with embedded images are created in-process via `fitz` and PIL (`Image.new`).
`image_store.save_extracted_image` is the real implementation so that AC-2 (path
naming) and AC-3 (dir auto-creation) are verified end-to-end.  `OSError` save
failure is tested by patching `image_store.save_extracted_image`.

## Test Environment

| Tool | Version |
|------|---------|
| pytest | 8.3.0 |
| fitz (PyMuPDF) | 1.24.0 (creates real PDFs with embedded images) |
| Pillow | 10.4.0 (creates PNG bytes for embedding) |
| unittest.mock | stdlib |
| tmp_path | pytest built-in fixture |

---

## Test Cases

### ImageExtractionRecord

| ID | Test Name | Description | AC/Edge |
|----|-----------|-------------|---------|
| TC-001 | `image_extraction_record_stores_attributes` | Instantiate; assert all four fields | Structure |

### extract_images_from_pdf — happy paths

| ID | Test Name | Description | AC/Edge |
|----|-----------|-------------|---------|
| TC-002 | `extracts_single_image_and_saves_png` | 1-page PDF, 1 image → 1 PNG file on disk | AC-1 |
| TC-003 | `saved_png_path_follows_naming_convention` | Path ends with `_page1_img1.png` | AC-2 |
| TC-004 | `returns_record_with_correct_metadata` | `image_path`, `source_file`, `page_num=1`, `folder_name` match | AC-5 |
| TC-005 | `auto_creates_output_directory` | Directory absent before call; exists after | AC-3 |
| TC-006 | `multiple_images_same_page_get_sequential_idx` | 2 images on page 1 → `_img1`, `_img2` in filenames | AC-2 |
| TC-007 | `multipage_pdf_collects_all_images` | 2 pages × 1 image each → 2 records | AC-5 |

### extract_images_from_pdf — empty / no-image pages

| ID | Test Name | Description | AC/Edge |
|----|-----------|-------------|---------|
| TC-008 | `page_with_no_images_returns_empty_list` | 1-page PDF with text only → `[]` | AC-4 |
| TC-009 | `empty_pdf_returns_empty_list` | 0-page PDF → `[]` | Edge |

### extract_images_from_pdf — small image filtering

| ID | Test Name | Description | AC/Edge |
|----|-----------|-------------|---------|
| TC-010 | `small_images_below_threshold_are_skipped` | 20×20 image in PDF → `[]` returned, no file written | Edge |
| TC-011 | `images_at_or_above_threshold_are_kept` | 32×32 image → 1 record returned | Edge |

### extract_images_from_pdf — error handling

| ID | Test Name | Description | AC/Edge |
|----|-----------|-------------|---------|
| TC-012 | `oserror_on_save_logs_warning_and_continues` | Patch `image_store.save_extracted_image` → OSError on 1st call; 2-image PDF → 1 record, WARNING logged | Edge |
| TC-013 | `raises_file_not_found_for_missing_pdf` | Non-existent path → `FileNotFoundError` | Error |

## Total: 13 test cases

## Test Design Notes

- **`_make_pdf_with_images(tmp_path, sizes)`**: Helper creates a single-page PDF and embeds one PNG image per entry in `sizes` (list of `(w, h)` tuples). Uses `PIL.Image.new` + `page.insert_image(rect, stream=buf)`.
- **TC-003/TC-006**: Check `os.path.basename(record.image_path)` against expected suffix patterns.
- **TC-010**: Create a PDF with a 20×20 image. Verify no PNG file is written in `tmp_path`.
- **TC-011**: Pass `min_dimension=32` explicitly (default); a 32×32 image is `min(32,32) = 32 >= 32` → kept.
- **TC-012**: `patch("image_extractor.image_store.save_extracted_image", side_effect=[OSError("disk full"), DEFAULT])` — first call raises, second succeeds; two-image PDF ensures the loop continues.
- **TC-013**: Call with a non-existent path; assert `FileNotFoundError` with message `"PDF file not found"`.
