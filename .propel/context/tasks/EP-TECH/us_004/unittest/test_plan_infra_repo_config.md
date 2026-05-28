# Unit Test Plan - task_004_repo_config_onboarding

## Requirement Reference

- **User Story**: us_004
- **Story Location**: .propel/context/tasks/EP-TECH/us_004/us_004.md
- **Layer**: Infra (repository configuration contract tests)
- **Related Test Plans**: None (single layer — no FE/BE/DB components)
- **Acceptance Criteria Covered**:
  - AC-1: `.gitignore` excludes `.env`, `data/`, `node_modules/`, `__pycache__/`, `*.pyc`, `.venv/`, `.vscode/`, `.idea/`
  - AC-2: `.env.example` documents `ANTHROPIC_API_KEY`, `DATABASE_URL`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` with placeholder values and descriptive comments
  - AC-3: `README.md` contains clone → cp .env.example → fill credentials → docker-compose up quickstart
  - AC-4: `data/` and `.env` are excluded by `.gitignore` (verified by AC-1 coverage)

---

## Test Plan Overview

This plan validates that the repository configuration files satisfy the contractual requirements of US_004. Tests are pure file-content assertions — they read the actual repository root files and verify required patterns/values are present. No mocking required (no external dependencies). All tests are isolated and can run in any order. Tests are located in `backend/tests/test_repo_config.py` and execute via `pytest` inside the backend Docker container or locally with `python -m pytest tests/test_repo_config.py`.

---

## Dependent Tasks

- None — these tests have no prerequisite story tasks.

---

## Components Under Test

| Component | Type | File Path | Responsibilities |
|-----------|------|-----------|------------------|
| `.gitignore` | Config file | `.gitignore` | Prevents accidental commit of secrets and generated artefacts |
| `.env.example` | Config template | `.env.example` | Documents all required environment variables with placeholders and comments |
| `README.md` | Documentation | `README.md` | Provides developer onboarding quickstart and env var reference |

---

## Test Cases

**Before writing test cases — full test list:**

| Test-ID | Summary | Type |
|---------|---------|------|
| TC-001 | .gitignore contains `.env` exclusion | positive |
| TC-002 | .gitignore contains `data/` exclusion | positive |
| TC-003 | .gitignore contains `node_modules/` exclusion | positive |
| TC-004 | .gitignore contains `__pycache__/` exclusion | positive |
| TC-005 | .gitignore excludes compiled Python files (*.pyc or *.py[cod]) | positive |
| TC-006 | .gitignore excludes `.venv` directory | positive |
| TC-007 | .gitignore excludes IDE directories `.vscode/` and `.idea/` | positive |
| TC-008 | .env.example defines all 5 required env vars as key=value | positive (parametrized × 5) |
| TC-009 | .env.example ANTHROPIC_API_KEY is a placeholder, not a real key | positive |
| TC-010 | .env.example variables each have a nearby descriptive comment | positive (parametrized × 5) |
| TC-011a | README.md contains `git clone` step | positive |
| TC-011b | README.md documents copying .env.example to .env | positive |
| TC-011c | README.md contains `docker-compose up` step | positive |
| TC-012 | README.md lists all required env vars | positive (parametrized × 5) |
| EC-001 | .gitignore does NOT exclude `.env.example` | edge_case |
| EC-002 | .env.example contains no real Anthropic API key pattern | edge_case (security) |

**Expanded test cases:**

| Test-ID | Type | Description | Given | When | Then | Assertions |
|---------|------|-------------|-------|------|------|------------|
| TC-001 | positive | `.env` is excluded by .gitignore | Repository root `.gitignore` file | File is read | `.env` appears as a standalone exclusion line | `any(line.strip() == ".env" for line in lines)` is True |
| TC-002 | positive | `data/` directory excluded | `.gitignore` file | File is read | `data/` pattern present in content | `"data/"` in content |
| TC-003 | positive | `node_modules/` excluded | `.gitignore` file | File is read | `node_modules/` or `node_modules` present | `"node_modules/"` or `"node_modules"` in content |
| TC-004 | positive | `__pycache__/` excluded | `.gitignore` file | File is read | `__pycache__/` or `__pycache__` present | assert check passes |
| TC-005 | positive | Compiled Python excluded | `.gitignore` file | File is read | `*.pyc` or `*.py[cod]` present | at least one pattern found |
| TC-006 | positive | `.venv` dir excluded | `.gitignore` file | File is read | `.venv/` or `.venv` present as a standalone line | line strip check passes |
| TC-007 | positive | IDE dirs excluded | `.gitignore` file | File is read | `.vscode/` and `.idea/` present | both patterns in content |
| TC-008 | positive | Required env var defined | `.env.example` file, var=`{VAR_NAME}` | File parsed | `VAR_NAME=` line exists | `re.search(r"^VAR_NAME\s*=", content, MULTILINE)` truthy |
| TC-009 | positive | ANTHROPIC_API_KEY is placeholder | `.env.example` has `ANTHROPIC_API_KEY=your-*` | Value parsed | Value does not start with `sk-ant-api0` | assert `not value.startswith("sk-ant-")` |
| TC-010 | positive | Var has comment | `.env.example`, each required var | Lines scanned | A `#` comment line exists within 8 preceding lines | `any(ln.startswith("#") for ln in preceding)` |
| TC-011a | positive | README has clone step | `README.md` | File read | Contains `git clone` | `"git clone" in content` |
| TC-011b | positive | README has env copy step | `README.md` | File read | Contains `.env.example` and `cp`/`copy` → `.env` pattern | regex search passes |
| TC-011c | positive | README has docker-compose step | `README.md` | File read | Contains `docker-compose up` | `"docker-compose up" in content` |
| TC-012 | positive | README documents each var | `README.md`, var=`{VAR_NAME}` | File read | `VAR_NAME` present in content | `var_name in content` |
| EC-001 | edge_case | .env.example NOT excluded | `.gitignore` lines | Stripped lines checked | `.env.example` does not appear as standalone exclusion | `".env.example" not in stripped_lines` |
| EC-002 | edge_case | No real API key in example | `.env.example` content | Regex scanned | No `sk-ant-api0[0-9]-[a-z0-9_-]{40,}` pattern found | `not real_key_re.search(content)` |

---

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `backend/tests/test_repo_config.py` | 16 test cases covering AC-1, AC-2, AC-3, AC-4, and 2 edge cases |

---

## Mocking Strategy

| Dependency | Mock Type | Mock Behavior | Return Value |
|------------|-----------|---------------|--------------|
| File System | None (real files) | Tests read actual repository config files via `pathlib.Path` | Actual file content strings |

No mocking required — tests assert on real file content, ensuring the repository state itself is valid.

---

## Test Data

| Scenario | Input Data | Expected Output |
|----------|------------|-----------------|
| Valid .gitignore | `.gitignore` file at project root | Contains all 8 required patterns |
| Valid .env.example | `.env.example` file at project root | Defines all 5 required vars with placeholders and comments |
| Valid README | `README.md` file at project root | Contains 3 quickstart steps and all 5 env var names |
| Placeholder API key | `ANTHROPIC_API_KEY=your-anthropic-api-key-here` | Does not match `sk-ant-api0*` pattern |
| No real key in example | Full `.env.example` content | No match for `sk-ant-api0[0-9]-[a-z0-9_-]{40,}` regex |

---

## Test Commands

- **Run all US_004 tests**: `pytest tests/test_repo_config.py -v`
- **Run with coverage**: `pytest tests/test_repo_config.py -v --cov=. --cov-report=term-missing`
- **Run single test**: `pytest tests/test_repo_config.py::test_gitignore_excludes_dot_env -v`
- **Run in Docker**: `docker-compose run --rm backend sh -c "pip install -r requirements-test.txt && pytest tests/test_repo_config.py -v"`

---

## Coverage Target

- **Line Coverage**: 100% (all test cases cover file-content assertions — no branches in test code)
- **Branch Coverage**: 100%
- **Critical Paths**: All 16 test cases must pass — they are the acceptance gate for US_004

---

## Documentation References

- **pytest docs**: https://docs.pytest.org/en/stable/ (pytest 8.x)
- **Project Test Patterns**: `backend/tests/test_config.py` — parametrized pytest pattern, monkeypatch usage
- **pathlib**: https://docs.python.org/3/library/pathlib.html
- **re module**: https://docs.python.org/3/library/re.html

---

## Implementation Checklist

- [x] Create `backend/tests/test_repo_config.py` with all 16 test cases
- [x] Set up `PROJECT_ROOT` path using `pathlib.Path(__file__).parent.parent.parent`
- [x] Implement `.gitignore` pattern tests (TC-001 through TC-007)
- [x] Implement `.env.example` content tests (TC-008 through TC-010, parametrized)
- [x] Implement `README.md` content tests (TC-011a, TC-011b, TC-011c, TC-012)
- [x] Implement edge case tests (EC-001, EC-002)
- [ ] Run test suite and confirm all 16 tests pass
