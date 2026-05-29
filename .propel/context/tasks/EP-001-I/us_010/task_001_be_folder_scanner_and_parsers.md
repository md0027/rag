# Task — task_001_be_folder_scanner_and_parsers

## Requirement Reference

- User Story: us_010
- Story Location: .propel/context/tasks/EP-001-I/us_010/us_010.md
- Acceptance Criteria:
  - AC-1: Recursively discovers all `.pdf`, `.docx`, `.txt` files including sub-subdirectories of arbitrary depth
  - AC-2: Silently skips unsupported extensions; only returns `.pdf`, `.docx`, `.txt` files
  - AC-3: Word document parser extracts paragraph text with positional metadata (paragraph index)
  - AC-4: Plain text reader returns full UTF-8 file content
  - AC-5: Encoding errors handled with `errors='replace'`, warning logged, returns recoverable text without exception
  - AC-6: Missing/non-existent folder raises `FileNotFoundError` or `ValueError` with descriptive message
- Edge Cases:
  - Password-protected .docx → python-docx raises exception; propagates to caller (pipeline marks file "error")
  - Empty folder → scanner returns `[]`; pipeline logs warning
  - Zero-byte .txt → reader returns empty string; downstream marks file "done" with 0 chunks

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

## Mobile References

| Reference Type | Value |
|----------------|-------|
| **Mobile Impact** | No |
| **Platform Target** | N/A |

## Applicable Technology Stack

| Layer | Technology | Version |
|-------|------------|---------|
| Backend | Python | 3.11 |
| Libraries | os, pathlib, logging | stdlib |
| Libraries | python-docx | 1.1.0 |

## Task Overview

Create three new backend modules and add `python-docx==1.1.0` to `requirements.txt`:

1. **`backend/folder_scanner.py`** — Recursive `.pdf`/`.docx`/`.txt` discovery (FR-001)
2. **`backend/docx_parser.py`** — Word document paragraph extraction with positional metadata (FR-005, TR-008)
3. **`backend/text_reader.py`** — UTF-8 plain text reader with encoding error fallback (FR-006)

## Dependent Tasks

- US_001: project scaffolding (Python environment, `requirements.txt`)

## Impacted Components

| Component | Action | Notes |
|-----------|--------|-------|
| `backend/folder_scanner.py` | CREATE | Recursive file discovery module |
| `backend/docx_parser.py` | CREATE | Word document paragraph parser |
| `backend/text_reader.py` | CREATE | UTF-8 text reader with fallback |
| `backend/requirements.txt` | UPDATE | Add `python-docx==1.1.0` |

## Implementation Plan

### folder_scanner.py
- `_SUPPORTED_EXTENSIONS = frozenset({".pdf", ".docx", ".txt"})`
- `scan_folder(folder_path: str) -> List[str]`:
  - Validate path exists (`FileNotFoundError`) and is a directory (`ValueError`)
  - `os.walk` with case-insensitive extension check via `.suffix.lower()`
  - Return `sorted(discovered)` for deterministic order

### docx_parser.py
- `ParagraphRecord` dataclass: `paragraph_index: int`, `text: str`
- `parse_docx(file_path: str) -> List[ParagraphRecord]`:
  - Validate file exists (`FileNotFoundError`)
  - `docx.Document(file_path)` — let python-docx exceptions propagate
  - `enumerate(document.paragraphs)` → list of `ParagraphRecord`

### text_reader.py
- `read_text_file(file_path: str) -> str`:
  - Validate file exists (`FileNotFoundError`)
  - Try `path.read_text(encoding="utf-8")`
  - On `UnicodeDecodeError`: `logger.warning(...)`, retry with `errors='replace'`

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `backend/folder_scanner.py` | Recursive file discovery |
| CREATE | `backend/docx_parser.py` | Word document parser |
| CREATE | `backend/text_reader.py` | UTF-8 text reader |
| UPDATE | `backend/requirements.txt` | Add python-docx==1.1.0 |

## Implementation Checklist

- [ ] Create `backend/folder_scanner.py` with `scan_folder` + `_SUPPORTED_EXTENSIONS`
- [ ] Create `backend/docx_parser.py` with `ParagraphRecord` dataclass + `parse_docx`
- [ ] Create `backend/text_reader.py` with `read_text_file` + encoding fallback
- [ ] Add `python-docx==1.1.0` to `backend/requirements.txt`
