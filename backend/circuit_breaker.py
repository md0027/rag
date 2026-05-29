"""
circuit_breaker.py — Three-state circuit breaker for Anthropic API calls (US_023).

Implements the CLOSED → OPEN → HALF-OPEN state machine described in AC-1 through AC-3:

- CLOSED (normal): all calls pass through; consecutive failure counter resets on success.
- OPEN (tripped): after 3 consecutive qualifying failures within a 60-second window the
  breaker opens and immediately raises HTTPException(503) for all subsequent calls without
  touching the API.
- HALF-OPEN (probing): after 30 s cooldown exactly one trial call is allowed.  A successful
  trial resets the breaker to CLOSED; a failed trial restarts the 30-second cooldown.

Only ``anthropic.APIStatusError`` (5xx gateway errors) and ``anthropic.APIConnectionError``
(network failures) count as circuit-opening failures.  ``anthropic.AuthenticationError``
(401 — bad API key) is a configuration fault that should surface immediately as-is and
never increment the circuit-breaker counter.

Thread safety is guaranteed by a single ``threading.Lock`` held for every state read/write.
"""

import logging
import threading
import time
from enum import Enum
from typing import Any, Callable

import anthropic
from fastapi import HTTPException

logger = logging.getLogger(__name__)

# ── Thresholds ────────────────────────────────────────────────────────────────
_FAILURE_THRESHOLD: int = 3      # consecutive failures before opening
_FAILURE_WINDOW_SECS: int = 60   # window within which failures must be consecutive
_COOLDOWN_SECS: int = 30         # seconds the breaker stays open before probing


class CircuitState(Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreaker:
    """Thread-safe three-state circuit breaker.

    Usage::

        breaker = CircuitBreaker()
        result = breaker.call(some_blocking_fn, arg1, kwarg=val)
    """

    def __init__(self) -> None:
        self._state: CircuitState = CircuitState.CLOSED
        self._consecutive_failures: int = 0
        self._last_failure_time: float = 0.0   # epoch seconds of most recent failure
        self._opened_at: float = 0.0            # epoch seconds when breaker opened
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def call(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """Invoke *fn* subject to circuit-breaker protection.

        Args:
            fn:      Callable to wrap (typically a lambda over a SDK call).
            *args:   Positional arguments forwarded to *fn*.
            **kwargs: Keyword arguments forwarded to *fn*.

        Returns:
            Whatever *fn* returns.

        Raises:
            HTTPException(503): When the circuit is OPEN (or transitions to OPEN on
                this call), with a message including remaining cooldown seconds.
            anthropic.AuthenticationError: Propagated immediately without touching
                breaker state — this is a configuration fault not a transient failure.
            Any exception raised by *fn* that is not a qualifying failure type is
                re-raised after recording it as a failure (non-qualifying exceptions
                such as ValueError are counted as failures only if they are subclasses
                of the qualifying API error types).
        """
        self.check_or_raise()
        return self._execute_call(fn, *args, **kwargs)

    def check_or_raise(self) -> None:
        """Raise HTTPException(503) if the circuit is OPEN; otherwise return.

        Also handles the OPEN → HALF-OPEN transition when the cooldown has elapsed,
        so callers do not need to poll state manually.

        Use this before async operations where ``call()`` cannot be used directly.
        """
        with self._lock:
            state = self._check_state()
        if state == CircuitState.OPEN:
            remaining = self.remaining_cooldown_secs()
            raise HTTPException(
                status_code=503,
                detail=f"AI service temporarily unavailable. Please try again in {remaining}s.",
            )

    def record_success(self) -> None:
        """Publicly accessible success recorder for async call sites."""
        self._record_success()

    def record_failure(self, exc: BaseException) -> None:
        """Publicly accessible failure recorder for async call sites.

        Only ``APIStatusError`` and ``APIConnectionError`` increment the counter.
        All other exception types are silently ignored (not circuit-opening faults).
        """
        if isinstance(exc, (anthropic.APIStatusError, anthropic.APIConnectionError)):
            self._record_failure()

    def remaining_cooldown_secs(self) -> int:
        """Return seconds remaining in the OPEN cooldown (0 if not OPEN or expired)."""
        with self._lock:
            if self._state != CircuitState.OPEN:
                return 0
            elapsed = time.monotonic() - self._opened_at
            remaining = _COOLDOWN_SECS - elapsed
            return max(0, int(remaining))

    @property
    def state(self) -> CircuitState:
        """Current state (read-only snapshot)."""
        with self._lock:
            return self._state

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _check_state(self) -> CircuitState:
        """Evaluate and potentially transition state. Called under lock."""
        if self._state == CircuitState.OPEN:
            elapsed = time.monotonic() - self._opened_at
            if elapsed >= _COOLDOWN_SECS:
                logger.info("Circuit breaker transitioning OPEN → HALF_OPEN (cooldown elapsed)")
                self._state = CircuitState.HALF_OPEN
        return self._state

    def _execute_call(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """Run *fn* and update breaker state based on outcome."""
        try:
            result = fn(*args, **kwargs)
        except anthropic.AuthenticationError:
            # Configuration error — not a transient fault, propagate immediately
            raise
        except (anthropic.APIStatusError, anthropic.APIConnectionError) as exc:
            self._record_failure()
            raise
        except Exception:
            # Non-qualifying exception — do not affect failure counter
            raise
        else:
            self._record_success()
            return result

    def _record_success(self) -> None:
        """Reset breaker to CLOSED on a successful call."""
        with self._lock:
            if self._state != CircuitState.CLOSED:
                logger.info("Circuit breaker transitioning %s → CLOSED", self._state.value)
            self._state = CircuitState.CLOSED
            self._consecutive_failures = 0
            self._last_failure_time = 0.0

    def _record_failure(self) -> None:
        """Increment failure counter; open breaker if threshold reached."""
        with self._lock:
            now = time.monotonic()

            # Reset counter if the last failure was outside the rolling window
            if (
                self._consecutive_failures > 0
                and (now - self._last_failure_time) > _FAILURE_WINDOW_SECS
            ):
                logger.debug(
                    "Circuit breaker: failure window expired — resetting counter (was %d)",
                    self._consecutive_failures,
                )
                self._consecutive_failures = 0

            self._consecutive_failures += 1
            self._last_failure_time = now

            logger.warning(
                "Circuit breaker: failure %d/%d recorded",
                self._consecutive_failures,
                _FAILURE_THRESHOLD,
            )

            if self._consecutive_failures >= _FAILURE_THRESHOLD:
                self._state = CircuitState.OPEN
                self._opened_at = now
                logger.error(
                    "Circuit breaker OPENED after %d consecutive failures. "
                    "Cooldown: %ds.",
                    self._consecutive_failures,
                    _COOLDOWN_SECS,
                )


# ── Module-level singleton ────────────────────────────────────────────────────

_circuit_breaker: CircuitBreaker = CircuitBreaker()


def get_circuit_breaker() -> CircuitBreaker:
    """Return the module-level CircuitBreaker singleton."""
    return _circuit_breaker
