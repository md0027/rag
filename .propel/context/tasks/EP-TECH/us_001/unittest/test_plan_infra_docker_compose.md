# Unit Test Plan — task_001_infra_docker_compose_setup

## Requirement Reference
- User Story: us_001
- Task: task_001_infra_docker_compose_setup.md
- Test Location: `backend/tests/test_main_health.py`
- Acceptance Criteria Under Test:
    - AC-1: `/health` endpoint returns `{"status": "ok", "version": "1.0.0"}` and HTTP 200
    - AC-2: Startup event creates `data/extracted_images` directory (best-effort, infrastructure concern)
    - AC-3: Missing `ANTHROPIC_API_KEY` triggers a warning, not an exception (no startup crash)
    - AC-4: CORS middleware is configured (not `allow_origins=["*"]`)
    - (AC-4 for Docker: postgres port not exposed — validated via compose file inspection, not a unit test)

## Test Framework
| Attribute | Value |
|-----------|-------|
| Framework | pytest 8.3 + httpx (AsyncClient via ASGI transport) |
| Async mode | asyncio (pytest-asyncio) |
| Test file | `backend/tests/test_main_health.py` |
| Fixtures file | `backend/tests/conftest.py` |
| Coverage target | ≥ 80% of `main.py` lines |

## Test Dependencies
```
pytest==8.3.0
pytest-asyncio==0.24.0
httpx==0.27.0
```
These are test-only dependencies added to `backend/requirements-test.txt`.

## Test Cases

### TC-001 — Health endpoint returns 200 + correct body
- **Test ID**: `test_health_returns_ok`
- **File**: `backend/tests/test_main_health.py`
- **Given**: Application starts with `ANTHROPIC_API_KEY` set
- **When**: `GET /health` is called
- **Then**: Status 200, body `{"status": "ok", "version": "1.0.0"}`
- **Type**: Happy path

### TC-002 — Health endpoint content-type is JSON
- **Test ID**: `test_health_content_type_json`
- **File**: `backend/tests/test_main_health.py`
- **Given**: Application is running
- **When**: `GET /health` is called
- **Then**: `Content-Type: application/json`
- **Type**: Happy path

### TC-003 — Missing ANTHROPIC_API_KEY does NOT raise at startup
- **Test ID**: `test_missing_api_key_warns_not_raises`
- **File**: `backend/tests/test_main_health.py`
- **Given**: `ANTHROPIC_API_KEY` is unset
- **When**: Startup event runs and `/health` is requested
- **Then**: No exception raised; response is still 200
- **Type**: Edge case / negative test

### TC-004 — CORS Origin header rejected for unknown origin
- **Test ID**: `test_cors_disallows_unknown_origin`
- **File**: `backend/tests/test_main_health.py`
- **Given**: Request from `http://evil.example.com`
- **When**: `OPTIONS /health` with `Origin: http://evil.example.com`
- **Then**: Response does not contain `Access-Control-Allow-Origin: http://evil.example.com`
- **Type**: Security / OWASP A05 (Misconfiguration)

### TC-005 — CORS Origin header allowed for Vite dev server
- **Test ID**: `test_cors_allows_vite_origin`
- **File**: `backend/tests/test_main_health.py`
- **Given**: Request from `http://localhost:5173`
- **When**: `OPTIONS /health` with `Origin: http://localhost:5173`
- **Then**: Response contains `Access-Control-Allow-Origin: http://localhost:5173`
- **Type**: Happy path / security

### TC-006 — Unknown route returns 404
- **Test ID**: `test_unknown_route_returns_404`
- **File**: `backend/tests/test_main_health.py`
- **Given**: Application is running
- **When**: `GET /nonexistent` is called
- **Then**: Status 404
- **Type**: Edge case

## Test File Structure
```
backend/
├── requirements.txt
├── requirements-test.txt      ← pytest, httpx, pytest-asyncio
├── main.py
└── tests/
    ├── __init__.py
    ├── conftest.py             ← AsyncClient fixture
    └── test_main_health.py    ← TC-001 through TC-006
```

## Mocking Strategy
- **`os.makedirs`**: Not mocked — actual temp dir creation is harmless in test context
- **`ANTHROPIC_API_KEY`**: Use `monkeypatch.delenv` to simulate missing env var (TC-003)
- **No database connection**: Tests run against the FastAPI ASGI app in-process; no PostgreSQL needed

## Coverage Targets
| Module | Required Coverage |
|--------|------------------|
| `main.py` | ≥ 80% |

## Validation Checklist
- [ ] All 6 test cases defined
- [ ] `conftest.py` provides reusable `AsyncClient` fixture
- [ ] `requirements-test.txt` created with pytest, httpx, pytest-asyncio
- [ ] TC-003 (no startup crash on missing key) passes
- [ ] TC-004 (CORS security) passes — unknown origin not echoed
- [ ] TC-005 (CORS allowed) passes — `localhost:5173` allowed
- [ ] `pytest backend/tests/ -v` exits 0
