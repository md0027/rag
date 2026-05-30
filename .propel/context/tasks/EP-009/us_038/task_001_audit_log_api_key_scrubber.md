# Task - task_001_audit_log_api_key_scrubber

## Requirement Reference
- User Story: us_038
- Story Location: .propel/context/tasks/EP-009/us_038/us_038.md
- Acceptance Criteria:
    - AC-3: API Key Never Appears in Log Files — scrubber function replacing `sk-ant-[A-Za-z0-9-_]+` with `[REDACTED]`; assertion `"sk-ant-" not in log_content` passes after every write (OWASP A09)
- Edge Case:
    - Partial key in exception messages: the exception handler must not forward raw exception messages to the log file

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
| Framework | FastAPI | 0.115.x |
| Library | python-dotenv | 1.x |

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

Add a belt-and-suspenders API key scrubber to `audit_logger.py`. Even though the current implementation only writes operational metadata (no raw text), OWASP A09 and AC-3 require a dedicated scrubber function `_scrub_sensitive(text: str) -> str` that uses a regex to replace any occurrence of `sk-ant-[A-Za-z0-9-_]+` with `[REDACTED]` before writing to the log file. This ensures that if future callers accidentally pass sensitive data (e.g., via the CRITICAL error path that logs session_id/status), the key is always redacted.

## Dependent Tasks
- None

## Impacted Components
- `backend/audit_logger.py` — add `_scrub_sensitive()` function; apply to every string written to the log

## Implementation Plan
1. Import `re` module (already in stdlib — no requirements change).
2. Define module-level compiled regex `_SENSITIVE_PATTERN = re.compile(r"sk-ant-[A-Za-z0-9\-_]+")`
3. Add `_scrub_sensitive(text: str) -> str` function: replaces all matches with `[REDACTED]`.
4. Apply `_scrub_sensitive()` to `line` (the JSON string) before writing it to the log file.
5. Also apply to the CRITICAL fallback log string in the OSError handler.

## Current Project State
```
backend/
├── audit_logger.py         ← MODIFY: add scrubber
├── main.py
├── config.py
└── tests/
    ├── test_audit_logger.py
    └── test_audit_integration.py
```

## Expected Changes
| Action | File Path | Description |
|--------|-----------|-------------|
| MODIFY | backend/audit_logger.py | Add `_SENSITIVE_PATTERN` regex, `_scrub_sensitive()` function, apply scrubber to log line before write |

## External References
- OWASP A09: Security Logging and Monitoring Failures — https://owasp.org/Top10/A09_2021-Security_Logging_and_Monitoring_Failures/

## Build Commands
- `cd backend && python -m pytest tests/test_audit_logger.py -v`

## Implementation Validation Strategy
- [ ] Unit tests pass
- [ ] `"sk-ant-" not in line` assertion holds after scrubbing in all write paths

## Implementation Checklist
- [ ] Import `re` at top of `audit_logger.py`
- [ ] Add `_SENSITIVE_PATTERN` compiled regex constant
- [ ] Add `_scrub_sensitive(text: str) -> str` function
- [ ] Apply `_scrub_sensitive(line)` before `fh.write(line)` in `write_audit_entry`
- [ ] Apply `_scrub_sensitive()` to the CRITICAL fallback log entry string in the OSError handler
