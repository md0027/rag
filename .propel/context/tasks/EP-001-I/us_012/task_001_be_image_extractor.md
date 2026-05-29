# Task — task_001_be_image_extractor

## Requirement Reference

- User Story: us_012
- Story Location: .propel/context/tasks/EP-001-I/us_012/us_012.md
- Acceptance Criteria:
  - AC-1: Extract each embedded image on a PDF page via `page.get_images()` + `doc.extract_image(xref)` / `fitz.Pixmap(doc, xref)`, save as PNG
  - AC-2: Save PNG at `{base_dir}/{folder_name}/{stem}_page{page_num}_img{img_idx}.png` where `img_idx` is 1-based per page
  - AC-3: Auto-create `data/extracted_images/{folder_name}/` with `os.makedirs(..., exist_ok=True)` (delegated to `image_store.save_extracted_image`)
  - AC-4: Page with no embedded images → returns `[]` for that page, no PNG written
  - AC-5: Returns `List[ImageExtractionRecord]` with `{image_path, source_file, page_num, folder_name}` for each saved PNG
- Edge Cases:
  - Non-PNG formats → always convert to PNG via `fitz.Pixmap(doc, xref).tobytes("png")`; CMYK → RGB conversion before save
  - Small images (< 32px shortest edge) → silently skipped; `_MIN_IMAGE_DIMENSION = 32`
  - `OSError` on disk write → WARNING logged, that image skipped, remaining images/pages continue
  - Special chars in source filename → `image_store.sanitise_filename_component` handles this (US_009)

## Design References

| Reference Type | Value |
|----------------|-------|
| **UI Impact** | No |
| **Figma URL** | N/A |

## Applicable Technology Stack

| Layer | Technology | Version |
|-------|------------|---------|
| Backend | Python | 3.11 |
| Libraries | PyMuPDF (fitz) | 1.24.0 (already in requirements) |
| Libraries | image_store | Local module (US_009) |
| Libraries | logging, dataclasses, pathlib | stdlib |

## Task Overview

Create `backend/image_extractor.py` — a single module exposing:

1. `ImageExtractionRecord` dataclass: `image_path: str`, `source_file: str`, `page_num: int`, `folder_name: str`
2. `_MIN_IMAGE_DIMENSION = 32` — minimum px on shortest edge; configurable via default parameter
3. `extract_images_from_pdf(file_path, folder_name, base_dir=..., min_dimension=32) -> List[ImageExtractionRecord]`:
   - Explicit `FileNotFoundError` before `fitz.open()` for consistent error messages
   - `with fitz.open(file_path) as doc` — resource-safe traversal
   - Per-page: `page.get_images(full=True)` → dimension filter → `fitz.Pixmap` → PNG bytes → `image_store.save_extracted_image`
   - `img_idx` 1-based, increments for every image passing the dimension filter (deterministic despite save failures)
   - Conversion errors: broad `except Exception` → WARNING, `continue`
   - Save errors: `except OSError` → WARNING, `continue`

No new `requirements.txt` changes needed — PyMuPDF and Pillow already added in US_011.

## Dependent Tasks

- US_001: project scaffolding
- US_009: `image_store.py` — `save_extracted_image`, `sanitise_filename_component`, `_DEFAULT_BASE_DIR`

## Impacted Components

| Component | Action | Notes |
|-----------|--------|-------|
| `backend/image_extractor.py` | CREATE | PDF embedded image extraction module |

## Implementation Checklist

- [ ] Define `ImageExtractionRecord` dataclass
- [ ] Define `_MIN_IMAGE_DIMENSION` constant
- [ ] Implement `extract_images_from_pdf` with FileNotFoundError guard
- [ ] Per-page loop: `get_images(full=True)` → dimension filter → Pixmap conversion → PNG bytes
- [ ] CMYK→RGB conversion: `if pix.n - pix.alpha > 3: pix = fitz.Pixmap(fitz.csRGB, pix)`
- [ ] Save via `image_store.save_extracted_image`, catch `OSError` per image
- [ ] Catch conversion exceptions broadly; log WARNING and continue
- [ ] `img_idx` starts at 1, increments every image passing dimension filter
