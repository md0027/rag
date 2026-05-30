# Task - task_002_chunker_section_header_precision

## Requirement Reference
- User Story: us_039
- Story Location: .propel/context/tasks/EP-009/us_039/us_039.md
- Acceptance Criteria:
    - AC-4: Section headers (`IMPRESSION:`, `FINDINGS:`, `TECHNIQUE:`, `HISTORY:`, `CONCLUSION:`) appear verbatim in at least one output chunk; chunker detects via `r'\b(IMPRESSION|FINDINGS|TECHNIQUE|HISTORY|CONCLUSION)\s*:'`; split preferred at these boundaries
    - AC-5: Medical terms pass through character-for-character identical; no synonym substitution, spell-correction, stemming, or paraphrasing applied
- Edge Case:
    - Section header mid-paragraph without leading newline: detected via regex `r'\b(IMPRESSION|FINDINGS|TECHNIQUE|HISTORY|CONCLUSION)\s*:'`
    - Non-ASCII radiology text (Greek letters, α, β) passes through unchanged

## Design References (Frontend Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **UI Impact** | No |
| **Figma URL** | N/A |
| **Wireframe Status** | N/A |
| **Wireframe Type** | N/A |
| **Wireframe Path/URL** | N/A |
| **Screen Spec** | N/A |
| **UXR Requirements** | N/A |
| **Design Tokens** | N/A |

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Backend | Python | 3.11 |

## AI References (AI Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **AI Impact** | No |
| **AIR Requirements** | N/A |
| **AI Pattern** | N/A |
| **Prompt Template Path** | N/A |
| **Guardrails Config** | N/A |
| **Model Provider** | N/A |

## Mobile References (Mobile Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **Mobile Impact** | No |
| **Platform Target** | N/A |
| **Min OS Version** | N/A |
| **Mobile Framework** | N/A |

## Task Overview

Update `_SECTION_PATTERN` in `chunker.py` to use `\s*:` so it matches section headers more precisely (e.g., `IMPRESSION:` or `FINDINGS :` but not "impression" used as a common noun mid-sentence). This satisfies the edge case in AC-4 about mid-paragraph header detection with the exact regex specified by the user story. AC-5 is already satisfied — the chunker's `" ".join(tokens)` approach preserves all input text character-for-character; no code change is needed beyond the regex precision improvement.

## Dependent Tasks
- None (can run in parallel with task_001)

## Impacted Components
- `backend/chunker.py` — update `_SECTION_PATTERN` to require `\s*:` after header word

## Implementation Plan
1. In `chunker.py`, update `_SECTION_PATTERN` from:
   ```python
   _SECTION_PATTERN: re.Pattern = re.compile(
       r"\b(FINDINGS|IMPRESSION|TECHNIQUE|HISTORY|CONCLUSION)\b",
       re.IGNORECASE,
   )
   ```
   To:
   ```python
   _SECTION_PATTERN: re.Pattern = re.compile(
       r"\b(FINDINGS|IMPRESSION|TECHNIQUE|HISTORY|CONCLUSION)\s*:",
       re.IGNORECASE,
   )
   ```
2. The `group(1)` capture in `_detect_section()` still returns only the header word (no colon), so `.upper()` still works correctly.
3. `_find_section_starts()` is unaffected — it operates on individual tokens using `re.sub(r"[^A-Za-z]", "", tok)` which already strips colons.

## Current Project State
```
backend/
├── chunker.py          ← MODIFY: update _SECTION_PATTERN to require \s*:
└── tests/
    └── test_chunker.py
```

## Expected Changes
| Action | File Path | Description |
|--------|-----------|-------------|
| MODIFY | backend/chunker.py | Update `_SECTION_PATTERN` to use `\s*:` instead of bare `\b` at end |

## External References
- Python re module: https://docs.python.org/3/library/re.html

## Build Commands
- `cd backend && python -m pytest tests/test_chunker.py -v`

## Implementation Validation Strategy
- [ ] `_detect_section("IMPRESSION: The lung fields are clear.")` returns `"IMPRESSION"`
- [ ] `_detect_section("The overall impression was positive")` returns `None` (no colon)
- [ ] Verbatim text pass-through tests pass
- [ ] Existing chunker tests unaffected

## Implementation Checklist
- [ ] Update `_SECTION_PATTERN` regex to `\s*:` variant
- [ ] Verify `_detect_section()` still returns uppercase header name (group(1) unchanged)
- [ ] Verify `_find_section_starts()` logic unaffected
- [ ] Existing test suite passes
