"""
test_circuit_breaker.py — Unit tests for the CircuitBreaker state machine (US_023).

Coverage:
  TC-001  CLOSED: call() passes through and returns fn result
  TC-002  CLOSED: success resets failure counter
  TC-003  OPEN triggered after 3 consecutive APIStatusError failures
  TC-004  OPEN blocks next call without invoking fn
  TC-005  HALF-OPEN: trial success → CLOSED
  TC-006  HALF-OPEN: trial failure → OPEN, cooldown restarted
  TC-007  remaining_cooldown_secs() returns correct value when OPEN
  TC-008  remaining_cooldown_secs() returns 0 when CLOSED
  EC-001  Non-consecutive failures (>60 s gap) do not open breaker
  EC-002  AuthenticationError does not increment counter
  EC-003  Non-qualifying exception does not increment counter
  EC-004  APIConnectionError counts as circuit-opening failure
  TC-009  check_or_raise() does nothing on CLOSED
  TC-010  check_or_raise() raises HTTPException on OPEN
  TC-011  record_success() resets state to CLOSED
  TC-012  record_failure() increments counter for qualifying exceptions
  TC-013  record_failure() ignores non-qualifying exceptions
"""

import os
import sys
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
import anthropic
from fastapi import HTTPException

from circuit_breaker import (
    CircuitBreaker,
    CircuitState,
    _COOLDOWN_SECS,
    _FAILURE_THRESHOLD,
    _FAILURE_WINDOW_SECS,
    get_circuit_breaker,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_breaker() -> CircuitBreaker:
    """Return a fresh CircuitBreaker for each test."""
    return CircuitBreaker()


def _open_breaker(breaker: CircuitBreaker, t: float = 0.0) -> None:
    """Force the breaker to OPEN state by directly setting internal attributes."""
    with breaker._lock:
        breaker._state = CircuitState.OPEN
        breaker._consecutive_failures = _FAILURE_THRESHOLD
        breaker._opened_at = t


def _api_status_error() -> anthropic.APIStatusError:
    """Create a minimal APIStatusError instance."""
    mock_resp = MagicMock()
    mock_resp.status_code = 500
    mock_resp.headers = {}
    mock_resp.text = "Internal Server Error"
    return anthropic.APIStatusError("Internal Server Error", response=mock_resp, body={})


def _api_connection_error() -> anthropic.APIConnectionError:
    return anthropic.APIConnectionError(request=MagicMock())


# ---------------------------------------------------------------------------
# TC-001 — CLOSED: fn called and result returned
# ---------------------------------------------------------------------------


def test_closed_call_passes_through_and_returns_result():
    """TC-001: call() invokes fn and returns its result when CLOSED."""
    breaker = _make_breaker()
    fn = MagicMock(return_value="ok")

    result = breaker.call(fn)

    assert result == "ok"
    fn.assert_called_once()
    assert breaker.state == CircuitState.CLOSED


# ---------------------------------------------------------------------------
# TC-002 — CLOSED: success resets failure counter
# ---------------------------------------------------------------------------


def test_success_resets_failure_counter():
    """TC-002: A successful call after partial failures resets consecutive counter."""
    breaker = _make_breaker()
    # Simulate 2 failures (below threshold)
    err = _api_status_error()
    fn_fail = MagicMock(side_effect=err)
    for _ in range(2):
        with pytest.raises(anthropic.APIStatusError):
            breaker.call(fn_fail)

    assert breaker._consecutive_failures == 2
    assert breaker.state == CircuitState.CLOSED

    # Now succeed
    fn_ok = MagicMock(return_value="ok")
    breaker.call(fn_ok)

    assert breaker._consecutive_failures == 0
    assert breaker.state == CircuitState.CLOSED


# ---------------------------------------------------------------------------
# TC-003 — OPEN triggered after 3 consecutive APIStatusError failures
# ---------------------------------------------------------------------------


def test_open_triggered_after_threshold_failures():
    """TC-003: After 3 consecutive APIStatusError, breaker transitions to OPEN."""
    breaker = _make_breaker()
    err = _api_status_error()
    fn = MagicMock(side_effect=err)

    with pytest.raises(anthropic.APIStatusError):
        breaker.call(fn)
    with pytest.raises(anthropic.APIStatusError):
        breaker.call(fn)

    # Third failure opens the breaker
    with pytest.raises(anthropic.APIStatusError):
        breaker.call(fn)

    assert breaker.state == CircuitState.OPEN


# ---------------------------------------------------------------------------
# TC-004 — OPEN: subsequent calls raise HTTPException without invoking fn
# ---------------------------------------------------------------------------


def test_open_blocks_calls_without_invoking_fn():
    """TC-004: When OPEN, call() raises HTTPException(503) and fn is never called."""
    breaker = _make_breaker()
    _open_breaker(breaker, t=0.0)

    fn = MagicMock(return_value="should not be called")

    with patch("circuit_breaker.time") as mock_time:
        mock_time.monotonic.return_value = 1.0  # 1 s elapsed — still in cooldown
        with pytest.raises(HTTPException) as exc_info:
            breaker.call(fn)

    assert exc_info.value.status_code == 503
    fn.assert_not_called()


# ---------------------------------------------------------------------------
# TC-005 — HALF-OPEN: trial success → CLOSED
# ---------------------------------------------------------------------------


def test_half_open_trial_success_closes_breaker():
    """TC-005: After cooldown, a successful trial transitions breaker to CLOSED."""
    breaker = _make_breaker()
    _open_breaker(breaker, t=0.0)

    fn = MagicMock(return_value="trial ok")

    with patch("circuit_breaker.time") as mock_time:
        # Cooldown has elapsed
        mock_time.monotonic.return_value = _COOLDOWN_SECS + 1.0
        result = breaker.call(fn)

    assert result == "trial ok"
    assert breaker.state == CircuitState.CLOSED
    assert breaker._consecutive_failures == 0


# ---------------------------------------------------------------------------
# TC-006 — HALF-OPEN: trial failure → OPEN, cooldown restarted
# ---------------------------------------------------------------------------


def test_half_open_trial_failure_reopens_breaker():
    """TC-006: A failed HALF-OPEN trial returns the breaker to OPEN and resets opened_at."""
    breaker = _make_breaker()
    _open_breaker(breaker, t=0.0)

    err = _api_status_error()
    fn = MagicMock(side_effect=err)

    with patch("circuit_breaker.time") as mock_time:
        mock_time.monotonic.return_value = _COOLDOWN_SECS + 1.0  # cooldown elapsed
        with pytest.raises(anthropic.APIStatusError):
            breaker.call(fn)

    assert breaker.state == CircuitState.OPEN
    # opened_at refreshed to the time at which re-open happened
    assert breaker._opened_at == _COOLDOWN_SECS + 1.0


# ---------------------------------------------------------------------------
# TC-007 — remaining_cooldown_secs() returns correct value when OPEN
# ---------------------------------------------------------------------------


def test_remaining_cooldown_secs_while_open():
    """TC-007: remaining_cooldown_secs() = COOLDOWN_SECS - elapsed when OPEN."""
    breaker = _make_breaker()
    _open_breaker(breaker, t=0.0)

    with patch("circuit_breaker.time") as mock_time:
        mock_time.monotonic.return_value = 15.0
        remaining = breaker.remaining_cooldown_secs()

    assert remaining == _COOLDOWN_SECS - 15


# ---------------------------------------------------------------------------
# TC-008 — remaining_cooldown_secs() returns 0 when CLOSED
# ---------------------------------------------------------------------------


def test_remaining_cooldown_secs_zero_when_closed():
    """TC-008: remaining_cooldown_secs() returns 0 when the breaker is CLOSED."""
    breaker = _make_breaker()
    assert breaker.remaining_cooldown_secs() == 0


# ---------------------------------------------------------------------------
# EC-001 — Non-consecutive failures (>60 s gap) do not open breaker
# ---------------------------------------------------------------------------


def test_non_consecutive_failures_do_not_open_breaker():
    """EC-001: Failures separated by >60 s reset the window; breaker stays CLOSED."""
    breaker = _make_breaker()
    err = _api_status_error()
    fn = MagicMock(side_effect=err)

    # Simulate 3 failures each 70 s apart
    times = [0.0, 70.0, 140.0]
    for t in times:
        with patch("circuit_breaker.time") as mock_time:
            mock_time.monotonic.return_value = t
            with pytest.raises(anthropic.APIStatusError):
                breaker.call(fn)

    # After each failure the 60 s window resets the counter
    assert breaker.state == CircuitState.CLOSED


# ---------------------------------------------------------------------------
# EC-002 — AuthenticationError does not increment counter
# ---------------------------------------------------------------------------


def test_authentication_error_does_not_increment_counter():
    """EC-002: AuthenticationError is a config fault; counter stays at 0."""
    breaker = _make_breaker()
    auth_err = anthropic.AuthenticationError(
        message="invalid key",
        response=MagicMock(status_code=401, headers={}, text="Unauthorized"),
        body={},
    )
    fn = MagicMock(side_effect=auth_err)

    with pytest.raises(anthropic.AuthenticationError):
        breaker.call(fn)

    assert breaker._consecutive_failures == 0
    assert breaker.state == CircuitState.CLOSED


# ---------------------------------------------------------------------------
# EC-003 — Non-qualifying exception does not increment counter
# ---------------------------------------------------------------------------


def test_non_qualifying_exception_does_not_increment_counter():
    """EC-003: ValueError is not a qualifying failure; counter unchanged."""
    breaker = _make_breaker()
    fn = MagicMock(side_effect=ValueError("bad value"))

    with pytest.raises(ValueError):
        breaker.call(fn)

    assert breaker._consecutive_failures == 0


# ---------------------------------------------------------------------------
# EC-004 — APIConnectionError counts as circuit-opening failure
# ---------------------------------------------------------------------------


def test_api_connection_error_opens_breaker():
    """EC-004: Network failures (APIConnectionError) also open the breaker."""
    breaker = _make_breaker()
    err = _api_connection_error()
    fn = MagicMock(side_effect=err)

    for _ in range(_FAILURE_THRESHOLD):
        with pytest.raises(anthropic.APIConnectionError):
            breaker.call(fn)

    assert breaker.state == CircuitState.OPEN


# ---------------------------------------------------------------------------
# TC-009 — check_or_raise() does nothing on CLOSED
# ---------------------------------------------------------------------------


def test_check_or_raise_does_nothing_on_closed():
    """TC-009: check_or_raise() returns normally when the breaker is CLOSED."""
    breaker = _make_breaker()
    breaker.check_or_raise()  # Should not raise


# ---------------------------------------------------------------------------
# TC-010 — check_or_raise() raises HTTPException on OPEN
# ---------------------------------------------------------------------------


def test_check_or_raise_raises_when_open():
    """TC-010: check_or_raise() raises HTTPException(503) when OPEN."""
    breaker = _make_breaker()
    _open_breaker(breaker, t=0.0)

    with patch("circuit_breaker.time") as mock_time:
        mock_time.monotonic.return_value = 5.0
        with pytest.raises(HTTPException) as exc_info:
            breaker.check_or_raise()

    assert exc_info.value.status_code == 503
    assert "unavailable" in exc_info.value.detail.lower()


# ---------------------------------------------------------------------------
# TC-011 — record_success() resets state to CLOSED
# ---------------------------------------------------------------------------


def test_record_success_resets_to_closed():
    """TC-011: record_success() transitions any state back to CLOSED."""
    breaker = _make_breaker()
    _open_breaker(breaker, t=0.0)
    assert breaker.state == CircuitState.OPEN

    breaker.record_success()

    assert breaker.state == CircuitState.CLOSED
    assert breaker._consecutive_failures == 0


# ---------------------------------------------------------------------------
# TC-012 — record_failure() increments counter for qualifying exceptions
# ---------------------------------------------------------------------------


def test_record_failure_increments_counter_for_qualifying_exception():
    """TC-012: record_failure() increments counter when passed APIStatusError."""
    breaker = _make_breaker()
    err = _api_status_error()

    breaker.record_failure(err)

    assert breaker._consecutive_failures == 1


# ---------------------------------------------------------------------------
# TC-013 — record_failure() ignores non-qualifying exceptions
# ---------------------------------------------------------------------------


def test_record_failure_ignores_non_qualifying_exception():
    """TC-013: record_failure() with ValueError leaves counter at 0."""
    breaker = _make_breaker()
    breaker.record_failure(ValueError("not qualifying"))

    assert breaker._consecutive_failures == 0
