"""
test_audit_logger.py — Unit tests for audit_logger.py (US_024).

Coverage:
  TC-001  Valid entry written as a valid JSON line
  TC-002  Entry contains exactly the AC-2 / _ALLOWED_FIELDS set
  TC-003  Entries are appended, not overwritten (existing content preserved)
  TC-004  OSError is caught; CRITICAL logged; no exception propagated to caller
  TC-005  _init_log_dir() calls mkdir with parents=True, exist_ok=True
  EC-001  Concurrent writes produce complete, parseable JSON lines (thread safety)
"""

import json
import threading
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import audit_logger
from audit_logger import _ALLOWED_FIELDS, write_audit_entry


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _entry_kwargs(**overrides):
    base = dict(
        session_id="sess-abc",
        model="claude-haiku-4-5-20251001",
        prompt_tokens=100,
        completion_tokens=50,
        total_tokens=150,
        latency_ms=1234,
        status="success",
    )
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# TC-001 — valid entry written as valid JSON line
# ---------------------------------------------------------------------------


def test_write_audit_entry_produces_valid_json(tmp_path):
    """TC-001: Entry is a valid JSON object written to the patched log path."""
    log_file = tmp_path / "audit.log"
    with patch.object(audit_logger, "_LOG_PATH", log_file):
        write_audit_entry(**_entry_kwargs())

    lines = log_file.read_text().splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["session_id"] == "sess-abc"
    assert entry["status"] == "success"
    assert entry["latency_ms"] == 1234


# ---------------------------------------------------------------------------
# TC-002 — entry contains exactly _ALLOWED_FIELDS
# ---------------------------------------------------------------------------


def test_write_audit_entry_has_exact_allowed_fields(tmp_path):
    """TC-002: No extra or missing fields relative to _ALLOWED_FIELDS."""
    log_file = tmp_path / "audit.log"
    with patch.object(audit_logger, "_LOG_PATH", log_file):
        write_audit_entry(**_entry_kwargs())

    entry = json.loads(log_file.read_text().splitlines()[0])
    assert set(entry.keys()) == _ALLOWED_FIELDS


# ---------------------------------------------------------------------------
# TC-003 — entries appended; existing content preserved
# ---------------------------------------------------------------------------


def test_write_audit_entry_appends_not_overwrites(tmp_path):
    """TC-003: Second write preserves the first entry; both lines parseable."""
    log_file = tmp_path / "audit.log"
    with patch.object(audit_logger, "_LOG_PATH", log_file):
        write_audit_entry(**_entry_kwargs(status="success"))
        write_audit_entry(**_entry_kwargs(status="error"))

    lines = log_file.read_text().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["status"] == "success"
    assert json.loads(lines[1])["status"] == "error"


# ---------------------------------------------------------------------------
# TC-004 — OSError caught; CRITICAL logged; no exception propagated
# ---------------------------------------------------------------------------


def test_write_audit_entry_handles_oserror(tmp_path, caplog):
    """TC-004: Disk-full OSError is swallowed; CRITICAL entry emitted."""
    import logging

    log_file = tmp_path / "audit.log"

    class _FailOpen:
        """Context manager that raises OSError on __enter__."""
        def __enter__(self):
            raise OSError("No space left on device")
        def __exit__(self, *args):
            pass

    with (
        patch.object(audit_logger, "_LOG_PATH", log_file),
        patch.object(log_file, "open", return_value=_FailOpen()),
        caplog.at_level(logging.CRITICAL, logger="audit_logger"),
    ):
        # Must not raise
        write_audit_entry(**_entry_kwargs())

    assert any("Audit log write failed" in r.message for r in caplog.records)


# ---------------------------------------------------------------------------
# TC-005 — _init_log_dir creates directory with correct flags
# ---------------------------------------------------------------------------


def test_init_log_dir_creates_with_correct_kwargs():
    """TC-005: mkdir called with parents=True, exist_ok=True."""
    mock_dir = MagicMock(spec=Path)
    with patch.object(audit_logger, "_LOG_DIR", mock_dir):
        audit_logger._init_log_dir()

    mock_dir.mkdir.assert_called_once_with(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# EC-001 — concurrent writes produce complete JSON lines
# ---------------------------------------------------------------------------


def test_concurrent_writes_produce_complete_json_lines(tmp_path):
    """EC-001: 10 concurrent threads each write one entry; all 10 lines valid."""
    log_file = tmp_path / "audit.log"
    errors: list[Exception] = []

    def _worker(i: int):
        try:
            with patch.object(audit_logger, "_LOG_PATH", log_file):
                write_audit_entry(**_entry_kwargs(session_id=f"sess-{i}"))
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=_worker, args=(i,)) for i in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors, f"Thread errors: {errors}"
    lines = log_file.read_text().splitlines()
    assert len(lines) == 10
    for line in lines:
        assert json.loads(line)  # each line is valid JSON
