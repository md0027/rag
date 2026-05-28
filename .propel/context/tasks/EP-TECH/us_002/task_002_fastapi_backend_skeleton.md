# Task — task_002_fastapi_backend_skeleton

## Requirement Reference
- User Story: us_002
- Story Location: .propel/context/tasks/EP-TECH/us_002/us_002.md
- Acceptance Criteria:
    - AC-1: `main.py` contains FastAPI app initialisation, router registration (routers/chat.py, routers/ingest.py, routers/folders.py), and a config.py placeholder
    - AC-2: CORS middleware allows requests from `http://localhost:5173` with methods GET, POST, OPTIONS and headers Content-Type, Authorization
    - AC-3: python-dotenv loads `ANTHROPIC_API_KEY` and `DATABASE_URL` from `.env`; accessible via `os.getenv()` or config module
    - AC-4: `.env.example` documents all required env vars with placeholder values and comments (no real credentials)
    - AC-5: `requirements.txt` lists fastapi, uvicorn, python-dotenv, anthropic, psycopg2-binary, pgvector, pydantic, and other required deps
- Edge Cases:
    - Missing `.env` file: python-dotenv logs a warning, startup validation catches missing required vars with a descriptive error
    - CORS from origin other than localhost:5173: middleware rejects the request
    - Empty or malformed `.env`: python-dotenv handles gracefully; missing required vars caught at startup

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

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Backend | FastAPI + Uvicorn | FastAPI 0.115, Uvicorn 0.32 |
| Config | python-dotenv | 1.0 |
| AI Client | anthropic SDK | 0.40+ |
| Database driver | psycopg2-binary + pgvector | psycopg2-binary 2.9, pgvector 0.3+ |
| Validation | pydantic | 2.9 |

## Task Overview
Expand the minimal FastAPI skeleton created in US_001 into a properly structured project. Add a `config.py` module that validates required environment variables on startup, create stub routers under `backend/routers/` (chat, ingest, folders), register those routers in `main.py`, and expand `requirements.txt` with the full set of project dependencies needed by all downstream stories.

## Dependent Tasks
- Depends on: task_001_infra_docker_compose_setup (backend/main.py and requirements.txt already exist)
- Downstream: task_003 (React frontend skeleton), all EP-008 stories (chat, ingest, folders API)

## Impacted Components
| Component | Action | Notes |
|-----------|--------|-------|
| `backend/main.py` | MODIFY | Import config; include routers/chat, routers/ingest, routers/folders |
| `backend/config.py` | CREATE | Pydantic BaseSettings config with validation for required env vars |
| `backend/routers/__init__.py` | CREATE | Empty package marker |
| `backend/routers/chat.py` | CREATE | Stub APIRouter with placeholder POST /chat endpoint |
| `backend/routers/ingest.py` | CREATE | Stub APIRouter with placeholder POST /ingest endpoint |
| `backend/routers/folders.py` | CREATE | Stub APIRouter with placeholder GET /folders endpoint |
| `backend/requirements.txt` | MODIFY | Add anthropic, psycopg2-binary, pgvector, httpx |

## Implementation Plan
1. Update `backend/requirements.txt` with all project dependencies (AC-5)
2. Create `backend/config.py` — Pydantic BaseSettings loading from `.env`; validation raises `ValueError` on missing `ANTHROPIC_API_KEY` or `DATABASE_URL` (AC-3, edge case)
3. Create `backend/routers/__init__.py` — empty package init
4. Create `backend/routers/chat.py` — stub `APIRouter` at prefix `/chat`, placeholder POST endpoint returning 501
5. Create `backend/routers/ingest.py` — stub `APIRouter` at prefix `/ingest`, placeholder POST endpoint returning 501
6. Create `backend/routers/folders.py` — stub `APIRouter` at prefix `/folders`, placeholder GET endpoint returning 501
7. Update `backend/main.py` — import `get_settings`, include all three routers with prefixes, use config for CORS origins

## Current Project State
```
backend/
├── Dockerfile
├── main.py           ← exists (US_001): health endpoint, CORS, dotenv load
├── requirements.txt  ← exists (US_001): fastapi, uvicorn, python-dotenv, pydantic
├── requirements-test.txt
└── tests/
    ├── __init__.py
    ├── conftest.py
    └── test_main_health.py
```

## Expected Changes
| Action | File Path | Description |
|--------|-----------|-------------|
| MODIFY | backend/requirements.txt | Add anthropic, psycopg2-binary, pgvector, httpx |
| CREATE | backend/config.py | Pydantic BaseSettings config module |
| CREATE | backend/routers/__init__.py | Package init |
| CREATE | backend/routers/chat.py | Chat router stub |
| CREATE | backend/routers/ingest.py | Ingest router stub |
| CREATE | backend/routers/folders.py | Folders router stub |
| MODIFY | backend/main.py | Include routers, use config module |

## Build Commands
```bash
# Install updated deps
pip install -r backend/requirements.txt

# Run backend locally
cd backend && uvicorn main:app --reload

# Run tests
cd backend && pytest tests/ -v
```

## Implementation Validation Strategy
- [ ] Unit tests pass
- [ ] `GET /health` still returns 200 after router additions
- [ ] `GET /chat` returns 405 (method not allowed) or 404, POST returns 501
- [ ] `GET /folders` returns 501
- [ ] App starts with valid `.env` containing ANTHROPIC_API_KEY and DATABASE_URL
- [ ] App fails fast with descriptive error when ANTHROPIC_API_KEY is missing
- [ ] CORS header `Access-Control-Allow-Origin: http://localhost:5173` present on OPTIONS /health
- [ ] CORS rejects requests from unknown origins

## Implementation Checklist
- [ ] `requirements.txt` updated with anthropic, psycopg2-binary, pgvector, httpx
- [ ] `config.py` created with Pydantic BaseSettings; validates ANTHROPIC_API_KEY and DATABASE_URL
- [ ] `routers/__init__.py` created (empty)
- [ ] `routers/chat.py` created with APIRouter prefix `/chat`
- [ ] `routers/ingest.py` created with APIRouter prefix `/ingest`
- [ ] `routers/folders.py` created with APIRouter prefix `/folders`
- [ ] `main.py` updated to include all three routers
- [ ] `main.py` startup_event uses config validation (not manual os.environ check)
