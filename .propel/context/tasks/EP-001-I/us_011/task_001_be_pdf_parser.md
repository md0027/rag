# Task — task_001_be_pdf_parser

## Requirement Reference

- User Story: us_011
- Story Location: .propel/context/tasks/EP-001-I/us_011/us_011.md
- Acceptance Criteria:
  - AC-1: Extracts full text per page with PyMuPDF (`fitz`), returns 1-based page number metadata
  - AC-2: OCR is only triggered when stripped text length < threshold (10 chars); selectable text pages skip OCR
  - AC-3: OCR confidence logged at DEBUG with format `[OCR] page={page_num} confidence={score:.1f}`
  - AC-4: Multi-page PDF returns list of `PageRecord` items in 1-based page order
  - AC-5: Corrupt/unreadable PDF raises a descriptive exception; caller marks file "error" and continues
- Edge Cases:
  - `TesseractNotFoundError` → log error, add page record with `text=""`, continue remaining pages
  - Mix of selectable text and image-only pages → OCR only on scanned pages
  - OCR confidence < 30 → additional WARNING log beyond the standard DEBUG
  - Hundreds of pages → process one page at a time using `with fitz.open(...) as doc`

## Design References

| Reference Type | Value |
|----------------|-------|
| **UI Impact** | No |
| **Figma URL** | N/A |

## Applicable Technology Stack

| Layer | Technology | Version |
|-------|------------|---------|
| Backend | Python | 3.11 |
| Libraries | PyMuPDF (fitz) | 1.24.0 |
| Libraries | pytesseract | 0.3.13 |
| Libraries | Pillow (PIL) | 10.4.0 |
| Libraries | io, logging, pathlib | stdlib |

## Task Overview

Create `backend/pdf_parser.py` — a single module exposing:

1. `PageRecord` dataclass: `page_num: int`, `text: str`, `ocr_used: bool`
2. Module constants: `_OCR_TEXT_THRESHOLD = 10`, `_OCR_LOW_CONFIDENCE_THRESHOLD = 30.0`, `_OCR_RENDER_SCALE = 2.0`
3. `_render_page_image(fitz_page)` — internal; renders fitz page to PIL Image at 2× zoom
4. `_run_ocr(fitz_page, page_num)` — internal; calls `pytesseract.image_to_data`; returns `(text, confidence)`
5. `parse_pdf(file_path)` — public; iterates pages with `with fitz.open(...)`, selects text or OCR path per page

Add `PyMuPDF==1.24.0`, `pytesseract==0.3.13`, `Pillow==10.4.0` to `backend/requirements.txt`.

## Dependent Tasks

- US_001: project scaffolding

## Impacted Components

| Component | Action | Notes |
|-----------|--------|-------|
| `backend/pdf_parser.py` | CREATE | PDF text extraction + OCR fallback module |
| `backend/requirements.txt` | UPDATE | Add PyMuPDF, pytesseract, Pillow |

## Implementation Checklist

- [ ] Define `PageRecord` dataclass
- [ ] Define module constants (`_OCR_TEXT_THRESHOLD`, `_OCR_LOW_CONFIDENCE_THRESHOLD`, `_OCR_RENDER_SCALE`)
- [ ] Implement `_render_page_image` — fitz pixmap → PNG bytes → PIL Image
- [ ] Implement `_run_ocr` — `image_to_data`, compute mean confidence, join word tokens
- [ ] Implement `parse_pdf` — explicit `FileNotFoundError`, `with fitz.open`, per-page branch, OCR exception handling
- [ ] Add three new dependencies to `requirements.txt`
