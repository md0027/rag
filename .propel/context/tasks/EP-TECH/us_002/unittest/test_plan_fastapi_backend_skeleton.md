# Unit Test Plan — task_002_fastapi_backend_skeleton

## Requirement Reference
- User Story: us_002
- Task: task_002_fastapi_backend_skeleton.md
- Test Location: `backend/tests/test_backend_skeleton.py`, `backend/tests/test_config.py`
- Acceptance Criteria Under Test:
    - AC-1: Router prefixes `/chat`, `/ingest`, `/folders` are registered in the app
    - AC-2: CORS allows `http://localhost:5173`; rejects unknown origins
    - AC-3: `get_settings()` loads ANTHROPIC_API_KEY and DATABASE_URL from env; accessible via config module
    - Edge: Missing ANTHROPIC_API_KEY raises ValidationError at startup (fail-fast)
    - Edge: Placeholder API key (`your-*`) raises ValidationError
    - Edge: Invalid DATABASE_URL (non-postgresql://) raises ValidationError

## Test Framework
| Attribute | Value |
|-----------|-------|
| Framework | pytest 8.3 + httpx (AsyncClient via ASGI transport) |
| Async mode | asyncio (pytest-asyncio) |
| Test files | `backend/tests/test_backend_skeleton.py`, `backend/tests/test_config.py` |
| Coverage target | ≥ 80% of `main.py` + `config.py` lines |

## Test Cases

### Config Tests — `test_config.py`

#### TC-001 — Valid env loads settings correctly
- **Test ID**: `test_settings_loads_valid_env`
- **Given**: ANTHROPIC_API_KEY and DATABASE_URL are set to valid values
- **When**: `get_settings()` is called
- **Then**: Returns Settings with matching field values
- **Type**: Happy path

#### TC-002 — Missing ANTHROPIC_API_KEY raises ValidationError
- **Test ID**: `test_missing_api_key_raises`
- **Given**: ANTHROPIC_API_KEY is not set in environment
- **When**: `get_settings()` is called (after cache clear)
- **Then**: `pydantic_core.ValidationError` is raised mentioning `anthropic_api_key`
- **Type**: Edge case / fail-fast

#### TC-003 — Placeholder API key raises ValidationError
- **Test ID**: `test_placeholder_api_key_raises`
- **Given**: ANTHROPIC_API_KEY is set to `your-anthropic-api-key-here`
- **When**: `get_settings()` is called
- **Then**: `ValidationError` is raised with a message about placeholder value
- **Type**: Edge case / security

#### TC-004 — Missing DATABASE_URL raises ValidationError
- **Test ID**: `test_missing_database_url_raises`
- **Given**: DATABASE_URL is not set in environment
- **When**: `get_settings()` is called
- **Then**: `ValidationError` is raised mentioning `database_url`
- **Type**: Edge case / fail-fast

#### TC-005 — Invalid DATABASE_URL scheme raises ValidationError
- **Test ID**: `test_invalid_database_url_raises`
- **Given**: DATABASE_URL is set to `mysql://localhost/db`
- **When**: `get_settings()` is called
- **Then**: `ValidationError` is raised mentioning DATABASE_URL scheme requirement
- **Type**: Edge case

### Router / App Tests — `test_backend_skeleton.py`

#### TC-006 — Chat router is registered (POST /chat returns 501)
- **Test ID**: `test_chat_router_registered`
- **Given**: App is running with valid config
- **When**: `POST /chat` is called
- **Then**: Status 501 with `{"detail": "Not implemented. See US_034."}`
- **Type**: Happy path (stub)

#### TC-007 — Ingest router is registered (POST /ingest returns 501)
- **Test ID**: `test_ingest_router_registered`
- **Given**: App is running with valid config
- **When**: `POST /ingest` is called
- **Then**: Status 501
- **Type**: Happy path (stub)

#### TC-008 — Folders router is registered (GET /folders returns 501)
- **Test ID**: `test_folders_router_registered`
- **Given**: App is running with valid config
- **When**: `GET /folders` is called
- **Then**: Status 501
- **Type**: Happy path (stub)

#### TC-009 — Health endpoint still works (regression from US_001)
- **Test ID**: `test_health_regression`
- **Given**: App is running with valid config
- **When**: `GET /health` is called
- **Then**: Status 200, body `{"status": "ok", "version": "1.0.0"}`
- **Type**: Regression

#### TC-010 — CORS allows Vite origin
- **Test ID**: `test_cors_allows_localhost_5173`
- **Given**: Request from `http://localhost:5173`
- **When**: `OPTIONS /health` with matching Origin header
- **Then**: `Access-Control-Allow-Origin: http://localhost:5173`
- **Type**: Happy path / security

#### TC-011 — CORS rejects unknown origin
- **Test ID**: `test_cors_rejects_unknown_origin`
- **Given**: Request from `http://attacker.example.com`
- **When**: `OPTIONS /health` with attacker origin
- **Then**: `Access-Control-Allow-Origin` header does NOT contain attacker domain
- **Type**: Security / OWASP A05

## Test File Structure
```
backend/
└── tests/
    ├── __init__.py
    ├── conftest.py                   ← update with valid-config client fixture
    ├── test_main_health.py           ← US_001 tests (unchanged)
    ├── test_config.py                ← TC-001 to TC-005 (NEW)
    └── test_backend_skeleton.py      ← TC-006 to TC-011 (NEW)
```

## Mocking Strategy
- `get_settings.cache_clear()` called in test teardown to isolate each config test
- `monkeypatch.setenv` / `monkeypatch.delenv` to control env vars per test
- No database connection needed; tests run against ASGI app in-process

## Coverage Targets
| Module | Required Coverage |
|--------|------------------|
| `main.py` | ≥ 80% |
| `config.py` | ≥ 80% |

## Validation Checklist
- [ ] TC-001 to TC-005 all pass (config validation)
- [ ] TC-006 to TC-008 confirm router registration
- [ ] TC-009 confirms health endpoint regression is clean
- [ ] TC-010 and TC-011 confirm CORS security posture
- [ ] `pytest backend/tests/ -v` exits 0
