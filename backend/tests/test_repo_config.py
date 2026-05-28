"""
test_repo_config.py — Configuration contract tests for US_004
Repository Configuration & Developer Onboarding

Covers:
  TC-001  .gitignore contains a standalone '.env' exclusion line (AC-1)
  TC-002  .gitignore excludes the data/ directory (AC-1)
  TC-003  .gitignore excludes node_modules (AC-1)
  TC-004  .gitignore excludes __pycache__/ directory (AC-1)
  TC-005  .gitignore excludes compiled Python files (*.pyc or *.py[cod]) (AC-1)
  TC-006  .gitignore excludes .venv virtual environment directory (AC-1)
  TC-007  .gitignore excludes IDE directories .vscode/ and .idea/ (AC-1)
  TC-008  .env.example defines all required environment variables (AC-2) [parametrized]
  TC-009  .env.example ANTHROPIC_API_KEY value is a placeholder, not a real key (AC-2)
  TC-010  .env.example required variables each have a nearby descriptive comment (AC-2) [parametrized]
  TC-011a README.md contains a 'git clone' step (AC-3)
  TC-011b README.md documents copying .env.example to .env (AC-3)
  TC-011c README.md contains a 'docker-compose up' step (AC-3)
  TC-012  README.md lists all required environment variables (AC-3) [parametrized]
  EC-001  .gitignore does NOT exclude .env.example (it must be tracked in git)
  EC-002  .env.example contains no real-looking Anthropic API key (security)
"""

import pathlib
import re

import pytest

# Project root is two levels up from backend/tests/
# backend/tests/test_repo_config.py -> backend/ -> project root
PROJECT_ROOT = pathlib.Path(__file__).parent.parent.parent

REQUIRED_ENV_VARS = [
    "ANTHROPIC_API_KEY",
    "DATABASE_URL",
    "POSTGRES_USER",
    "POSTGRES_PASSWORD",
    "POSTGRES_DB",
]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _read(filename: str) -> str:
    """Read a file from the project root."""
    return (PROJECT_ROOT / filename).read_text(encoding="utf-8")


# ── AC-1: .gitignore patterns ─────────────────────────────────────────────────

def test_gitignore_excludes_dot_env():
    """TC-001: .gitignore contains a standalone '.env' exclusion line (AC-1)."""
    lines = _read(".gitignore").splitlines()
    assert any(line.strip() == ".env" for line in lines), (
        ".gitignore must contain a standalone '.env' exclusion line "
        "to prevent accidental commit of runtime credentials"
    )


def test_gitignore_excludes_data_directory():
    """TC-002: .gitignore excludes the data/ directory (AC-1)."""
    content = _read(".gitignore")
    assert "data/" in content, (
        ".gitignore must exclude data/ — extracted images and SQLite state "
        "must not be tracked in git"
    )


def test_gitignore_excludes_node_modules():
    """TC-003: .gitignore excludes node_modules (AC-1)."""
    content = _read(".gitignore")
    assert "node_modules/" in content or "node_modules" in content, (
        ".gitignore must exclude node_modules to prevent committing "
        "frontend dependency trees"
    )


def test_gitignore_excludes_pycache():
    """TC-004: .gitignore excludes __pycache__/ directory (AC-1)."""
    content = _read(".gitignore")
    assert "__pycache__/" in content or "__pycache__" in content, (
        ".gitignore must exclude __pycache__/ to prevent committing "
        "Python bytecode cache directories"
    )


def test_gitignore_excludes_compiled_python():
    """TC-005: .gitignore excludes compiled Python files via *.pyc or *.py[cod] (AC-1)."""
    content = _read(".gitignore")
    assert "*.pyc" in content or "*.py[cod]" in content, (
        ".gitignore must exclude compiled Python files (*.pyc). "
        "The glob *.py[cod] covering *.pyc / *.pyo / *.pyd is also acceptable."
    )


def test_gitignore_excludes_venv():
    """TC-006: .gitignore excludes the .venv virtual environment directory (AC-1)."""
    lines = _read(".gitignore").splitlines()
    # Accept '.venv/' (directory-only) or '.venv' (file/directory) as equivalent
    has_venv = any(line.strip() in (".venv/", ".venv") for line in lines)
    assert has_venv, (
        ".gitignore must exclude .venv/ to prevent committing "
        "the Python virtual environment"
    )


def test_gitignore_excludes_ide_directories():
    """TC-007: .gitignore excludes .vscode/ and .idea/ IDE directories (AC-1)."""
    content = _read(".gitignore")
    assert ".vscode/" in content or ".vscode" in content, (
        ".gitignore must exclude .vscode/ to prevent committing "
        "VS Code workspace settings"
    )
    assert ".idea/" in content or ".idea" in content, (
        ".gitignore must exclude .idea/ to prevent committing "
        "JetBrains IDE project files"
    )


# ── AC-2: .env.example content ────────────────────────────────────────────────

@pytest.mark.parametrize("var_name", REQUIRED_ENV_VARS)
def test_env_example_documents_variable(var_name):
    """TC-008: .env.example defines all required environment variables as key=value (AC-2)."""
    content = _read(".env.example")
    # Variable must appear as a key=value assignment line, not only inside a comment
    assert re.search(rf"^{re.escape(var_name)}\s*=", content, re.MULTILINE), (
        f".env.example must define {var_name} as a key=value assignment "
        f"so developers can copy it to .env and fill in their credentials"
    )


def test_env_example_anthropic_key_is_placeholder():
    """TC-009: ANTHROPIC_API_KEY in .env.example is a placeholder value, not a real key (AC-2)."""
    content = _read(".env.example")
    match = re.search(r"^ANTHROPIC_API_KEY\s*=\s*(.+)", content, re.MULTILINE)
    assert match, ".env.example must define ANTHROPIC_API_KEY"
    value = match.group(1).strip()
    # Real Anthropic keys start with 'sk-ant-' — a placeholder must never match this
    assert not value.startswith("sk-ant-"), (
        f"ANTHROPIC_API_KEY in .env.example must be a placeholder value, "
        f"not a real Anthropic API key. Found: {value!r}"
    )


@pytest.mark.parametrize("var_name", REQUIRED_ENV_VARS)
def test_env_example_variable_has_comment(var_name):
    """TC-010: Each required variable in .env.example has a nearby descriptive comment (AC-2)."""
    lines = _read(".env.example").splitlines()
    var_line_idx = next(
        (i for i, ln in enumerate(lines) if re.match(rf"^{re.escape(var_name)}\s*=", ln)),
        None,
    )
    assert var_line_idx is not None, f"{var_name} not found in .env.example"
    # A comment line must exist within the 8 lines preceding the variable
    preceding = lines[max(0, var_line_idx - 8) : var_line_idx]
    has_comment = any(ln.strip().startswith("#") for ln in preceding)
    assert has_comment, (
        f"No descriptive comment found near {var_name} in .env.example. "
        f"Each required variable must have an inline comment explaining its purpose."
    )


# ── AC-3: README.md setup instructions ────────────────────────────────────────

def test_readme_contains_clone_step():
    """TC-011a: README.md documents 'git clone' as the first setup step (AC-3)."""
    assert "git clone" in _read("README.md"), (
        "README.md must include a 'git clone' step so new contributors "
        "know how to obtain the repository"
    )


def test_readme_contains_env_copy_step():
    """TC-011b: README.md documents copying .env.example to .env (AC-3)."""
    content = _read("README.md")
    assert ".env.example" in content, (
        "README.md must reference .env.example in setup instructions"
    )
    # Accept 'cp .env.example .env' or 'copy .env.example .env' (Windows)
    assert re.search(r"(cp|copy)\s+\.env\.example\s+\.env", content), (
        "README.md must document the command to copy .env.example to .env "
        "so developers can create their local credential file"
    )


def test_readme_contains_docker_compose_step():
    """TC-011c: README.md documents 'docker-compose up' as the start command (AC-3)."""
    assert "docker-compose up" in _read("README.md"), (
        "README.md must include a 'docker-compose up' step so developers "
        "know the single command to start all services"
    )


@pytest.mark.parametrize("var_name", REQUIRED_ENV_VARS)
def test_readme_documents_env_variable(var_name):
    """TC-012: README.md lists all required environment variables (AC-3)."""
    assert var_name in _read("README.md"), (
        f"README.md must document the environment variable {var_name} "
        f"so developers understand what credentials are required"
    )


# ── Edge Cases ─────────────────────────────────────────────────────────────────

def test_gitignore_does_not_exclude_env_example():
    """EC-001: .gitignore must NOT exclude .env.example (it must be tracked in git).

    .env.example is a safe credential template that all contributors need.
    Excluding it would prevent new developers from seeing the required variables.
    """
    lines = _read(".gitignore").splitlines()
    stripped = [ln.strip() for ln in lines]
    assert ".env.example" not in stripped, (
        ".gitignore must not exclude .env.example — it is a tracked configuration "
        "template that new contributors need to create their local .env file"
    )


def test_env_example_no_real_api_key():
    """EC-002: .env.example must not contain any real-looking Anthropic API key (security).

    Verifies OWASP A02 (Sensitive Data Exposure): no production secrets in source control.
    """
    content = _read(".env.example")
    # Match the Anthropic key format: sk-ant-api0X-<40+ alphanumeric chars>
    real_key_pattern = re.compile(r"sk-ant-api0[0-9]-[a-zA-Z0-9_-]{40,}")
    assert not real_key_pattern.search(content), (
        ".env.example must not contain a real Anthropic API key. "
        "All secret values must use placeholder text (e.g. 'your-api-key-here')."
    )
