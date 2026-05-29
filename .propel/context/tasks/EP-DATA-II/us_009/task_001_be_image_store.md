# Task — task_001_be_image_store

## Requirement Reference

- User Story: us_009
- Story Location: .propel/context/tasks/EP-DATA-II/us_009/us_009.md
- Acceptance Criteria:
  - AC-1: Images stored at `data/extracted_images/{folder_name}/{sanitised_stem}_page{page_num}.png`
  - AC-2: Target directory auto-created with `os.makedirs(..., exist_ok=True)` on first save
  - AC-3: Deterministic filename `{source_filename_stem}_page{page_num}.png` enables lookup by source+page without querying the DB
  - AC-4: `data/extracted_images/{folder_name}/` directory independently deletable without affecting other folders or the vector DB
  - AC-5: `data/` is in `.gitignore` (already verified by US_004 tests — no implementation change needed here)
- Edge Cases:
  - Multiple images on same page → `{stem}_page{page_num}_img{img_idx}.png` suffix for `img_idx > 0`
  - Source filename with special characters → `sanitise_filename_component` replaces non-alphanumeric with `_`
  - Collision (different source files, same stem) → `logger.warning` logged; file overwritten
  - Disk full → `OSError` propagates from `open().write()`; caller marks file "error"

## Design References

| Reference Type | Value |
|----------------|-------|
| **UI Impact** | No |
| **Figma URL** | N/A |
| **Wireframe Status** | N/A |
| **Wireframe Type** | N/A |
| **Wireframe Path/URL** | N/A |
| **Screen Spec** | N/A |
| **UXR Requirements** | N/A |

## AI References

| Reference Type | Value |
|----------------|-------|
| **AI Impact** | No |
| **AIR Requirements** | N/A |
| **AI Pattern** | N/A |
| **Prompt Template Path** | N/A |
| **Guardrails Config** | N/A |
| **Model Provider** | N/A |

## Mobile References

| Reference Type | Value |
|----------------|-------|
| **Mobile Impact** | No |
| **Platform Target** | N/A |
| **Min OS Version** | N/A |
| **Mobile Framework** | N/A |

## Applicable Technology Stack

| Layer | Technology | Version |
|-------|------------|---------|
| Backend | Python | 3.11 |
| Libraries | os, shutil, re, pathlib | stdlib |

## Task Overview

Create `backend/image_store.py` — a pure-stdlib module providing deterministic path derivation and safe file-system I/O for extracted medical PNG images. Implements per-folder subdirectory isolation under `data/extracted_images/`, auto-creates directories on first save, and supports full folder image deletion. No external dependencies required.

## Dependent Tasks

- US_001: project scaffolding (data/ directory, startup hook in main.py already creates `data/extracted_images/`)

## Impacted Components

| Component | Action | Notes |
|-----------|--------|-------|
| `backend/image_store.py` | CREATE | New module — 5 public functions |

## Implementation Plan

1. **`_DEFAULT_BASE_DIR`** — module constant `"data/extracted_images"` matching `main.py` startup hook
2. **`sanitise_filename_component(text)`** — `re.sub(r'[^a-zA-Z0-9]', '_', text)`, collapse runs of `_`, strip leading/trailing `_`; return `'unknown'` if result is empty
3. **`derive_image_filename(source_file, page_num, img_idx=0)`** — `sanitise_filename_component(Path(source_file).stem)` + `_page{page_num}.png`; append `_img{img_idx}` suffix when `img_idx > 0`
4. **`derive_image_path(folder_name, source_file, page_num, img_idx=0, base_dir=_DEFAULT_BASE_DIR)`** — `os.path.join(base_dir, sanitised_folder, filename)`
5. **`save_extracted_image(image_bytes, folder_name, source_file, page_num, img_idx=0, base_dir=...)`** — derive path; `os.makedirs(dir, exist_ok=True)`; `logger.warning` if file already exists (collision); `open(path, "wb").write(bytes)`; return path; let `OSError` propagate
6. **`delete_folder_images(folder_name, base_dir=...)`** — `shutil.rmtree(folder_dir)` if dir exists; log info; no-op with debug log if absent

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `backend/image_store.py` | Image storage lifecycle module |

## Implementation Checklist

- [ ] Define `_DEFAULT_BASE_DIR` constant
- [ ] Implement `sanitise_filename_component(text)` with collapse + strip
- [ ] Implement `derive_image_filename()` with multi-image suffix support
- [ ] Implement `derive_image_path()` with sanitised folder in path
- [ ] Implement `save_extracted_image()` with auto-mkdir, collision warning, propagated OSError
- [ ] Implement `delete_folder_images()` with shutil.rmtree and no-op guard
