# Task - task_002_startup_api_key_validation

## Requirement Reference
- User Story: us_038
- Story Location: .propel/context/tasks/EP-009/us_038/us_038.md
- Acceptance Criteria:
    - AC-1: API Key Loaded via python-dotenv Only — key read exclusively via `os.environ.get("ANTHROPIC_API_KEY")` after `load_dotenv()` in the application entry point
    - AC-5: Missing API Key Produces Clear Startup Error — raises `ValueError("ANTHROPIC_API_KEY is required but not set. Add it to your .env file.")`, prints to stderr, exits non-zero; error message must NOT include any partial key value
- Edge Case:
    - Docker container CMD propagates non-zero exit so Docker Compose marks service as failed
    - Partial key in exception messages: the circuit breaker's `AuthenticationError` path logs only exception type and HTTP status — never the raw exception message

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
| Library | pydantic-settings | 2.x |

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

Update `main.py`'s startup event to explicitly check for the `ANTHROPIC_API_KEY` environment variable **after** `load_dotenv()` is called. If the key is absent or empty, raise `ValueError("ANTHROPIC_API_KEY is required but not set. Add it to your .env file.")` and print the message to `sys.stderr`. This produces the specific, clear error message required by AC-5, distinct from pydantic's `ValidationError`. The uvicorn startup lifecycle ensures the process exits non-zero when this exception propagates from the startup event.

## Dependent Tasks
- None (can run in parallel with task_001)

## Impacted Components
- `backend/main.py` — update `startup_event()` to add explicit API key check before pydantic validation

## Implementation Plan
1. Add `import sys` at the top of `main.py` (alongside existing `import os`).
2. In `startup_event()`, immediately after `load_dotenv()` resolves (it's called at module level), add an explicit check:
   ```python
   if not os.environ.get("ANTHROPIC_API_KEY"):
       msg = "ANTHROPIC_API_KEY is required but not set. Add it to your .env file."
       print(msg, file=sys.stderr)
       raise ValueError(msg)
   ```
3. Place this check **before** `get_settings()` so the error message is clean and specific.
4. Keep the existing `get_settings()` call for full pydantic validation of all other fields.

## Current Project State
```
backend/
├── main.py                 ← MODIFY: add explicit API key check in startup_event
├── config.py
└── tests/
    ├── test_main_health.py
    └── test_backend_skeleton.py
```

## Expected Changes
| Action | File Path | Description |
|--------|-----------|-------------|
| MODIFY | backend/main.py | Add `import sys`; add explicit `ANTHROPIC_API_KEY` check with `ValueError` and `sys.stderr` print in `startup_event()` before `get_settings()` call |

## External References
- FastAPI startup events: https://fastapi.tiangolo.com/advanced/events/
- python-dotenv: https://pypi.org/project/python-dotenv/

## Build Commands
- `cd backend && python -m pytest tests/test_main_health.py tests/test_backend_skeleton.py -v`

## Implementation Validation Strategy
- [ ] Unit tests pass
- [ ] Starting the app without `ANTHROPIC_API_KEY` raises `ValueError` with the exact message
- [ ] Starting the app with valid `ANTHROPIC_API_KEY` proceeds normally

## Implementation Checklist
- [ ] Add `import sys` to `main.py`
- [ ] Add explicit `ANTHROPIC_API_KEY` check in `startup_event()` before `get_settings()`
- [ ] Confirm `ValueError` message matches AC-5 exactly
- [ ] Confirm message is printed to `sys.stderr`
- [ ] Confirm no partial key value appears in the message
