"""
test_provider_registry.py — Unit tests for ProviderRegistry (US_025, AC-4, AC-5).

Coverage:
  TP-PR-001  get_provider("claude") returns a ClaudeProvider instance
  TP-PR-002  get_provider("ollama") returns an OllamaProvider instance
  TP-PR-003  get_provider("gemini") returns a GeminiProvider instance
  TP-PR-004  get_provider("unknown") raises ValueError
  TP-PR-005  register() + get_provider() works for custom providers
  TP-PR-006  register() rejects non-BaseProvider classes (TypeError)
  TP-PR-007  registered_names returns sorted list
  TP-PR-008  Fresh ProviderRegistry always has exactly the three built-in providers
"""

import sys
from unittest.mock import MagicMock, patch

import pytest

from base_provider import BaseProvider


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_settings(**overrides):
    """Return a mock Settings object with all provider fields set to safe defaults."""
    defaults = dict(
        anthropic_api_key="test-api-key",
        claude_model="claude-haiku-4-5-20251001",
        max_output_tokens=8192,
        custom_system_prompt=None,
        ollama_base_url="http://localhost:11434",
        ollama_model="llama3.2",
        gemini_api_key="test-gemini-key",
        gemini_model="gemini-1.5-flash",
        active_provider="claude",
    )
    defaults.update(overrides)
    obj = MagicMock()
    for k, v in defaults.items():
        setattr(obj, k, v)
    return obj


def _make_fresh_registry():
    """Import and return a fresh ProviderRegistry instance (not the module singleton)."""
    from provider_registry import ProviderRegistry

    return ProviderRegistry()


# ---------------------------------------------------------------------------
# TP-PR-001 — get_provider("claude") returns ClaudeProvider instance
# ---------------------------------------------------------------------------


def test_get_provider_claude_returns_claude_instance():
    """TP-PR-001: 'claude' key returns a ClaudeProvider instance (AC-4)."""
    from claude_provider import ClaudeProvider

    mock_settings = _make_settings()
    with patch("config.get_settings", return_value=mock_settings):
        # Patch anthropic clients inside ClaudeProvider.__init__
        with (
            patch("claude_provider.Anthropic"),
            patch("claude_provider.AsyncAnthropic"),
        ):
            registry = _make_fresh_registry()
            provider = registry.get_provider("claude")

    assert isinstance(provider, ClaudeProvider)


# ---------------------------------------------------------------------------
# TP-PR-002 — get_provider("ollama") returns OllamaProvider instance
# ---------------------------------------------------------------------------


def test_get_provider_ollama_returns_ollama_instance():
    """TP-PR-002: 'ollama' key returns an OllamaProvider instance (AC-4)."""
    from ollama_provider import OllamaProvider

    mock_settings = _make_settings()
    with patch("ollama_provider.get_settings", return_value=mock_settings):
        registry = _make_fresh_registry()
        provider = registry.get_provider("ollama")

    assert isinstance(provider, OllamaProvider)


# ---------------------------------------------------------------------------
# TP-PR-003 — get_provider("gemini") returns GeminiProvider instance
# ---------------------------------------------------------------------------


def test_get_provider_gemini_returns_gemini_instance():
    """TP-PR-003: 'gemini' key returns a GeminiProvider instance (AC-4)."""
    from gemini_provider import GeminiProvider

    genai_mock = MagicMock()
    model_instance = MagicMock()
    genai_mock.GenerativeModel.return_value = model_instance

    mock_settings = _make_settings()
    with (
        patch("gemini_provider.get_settings", return_value=mock_settings),
        patch.dict(sys.modules, {"google.generativeai": genai_mock}),
    ):
        registry = _make_fresh_registry()
        provider = registry.get_provider("gemini")

    assert isinstance(provider, GeminiProvider)


# ---------------------------------------------------------------------------
# TP-PR-004 — get_provider("unknown") raises ValueError
# ---------------------------------------------------------------------------


def test_unknown_provider_raises_value_error():
    """TP-PR-004: Unregistered key → ValueError with the key in the message."""
    registry = _make_fresh_registry()
    with pytest.raises(ValueError, match="Unknown provider: unknown"):
        registry.get_provider("unknown")


# ---------------------------------------------------------------------------
# TP-PR-005 — register() + get_provider() works for custom providers
# ---------------------------------------------------------------------------


def test_register_custom_provider_reachable():
    """TP-PR-005: Custom provider registered via register() is retrievable (AC-5)."""

    class DummyProvider(BaseProvider):
        def generate(self, messages, system, *, session_id=None):
            return "dummy"

        async def stream(self, messages, system, *, session_id=None):
            yield "data: dummy\n\n"
            yield "data: [DONE]\n\n"

        def supports_vision(self):
            return False

    registry = _make_fresh_registry()
    registry.register("dummy", DummyProvider)
    provider = registry.get_provider("dummy")

    assert isinstance(provider, DummyProvider)


# ---------------------------------------------------------------------------
# TP-PR-006 — register() rejects non-BaseProvider classes
# ---------------------------------------------------------------------------


def test_register_non_provider_raises_type_error():
    """TP-PR-006: register() with a class not subclassing BaseProvider → TypeError."""
    registry = _make_fresh_registry()
    with pytest.raises(TypeError):
        registry.register("bad", object)  # type: ignore[arg-type]


def test_register_non_class_raises_type_error():
    """TP-PR-006b: Passing a non-class instance also raises TypeError."""
    registry = _make_fresh_registry()
    with pytest.raises(TypeError):
        registry.register("bad", "not-a-class")  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# TP-PR-007 — registered_names returns sorted list
# ---------------------------------------------------------------------------


def test_registered_names_sorted():
    """TP-PR-007: registered_names property returns names in alphabetical order."""
    registry = _make_fresh_registry()
    names = registry.registered_names
    assert names == sorted(names)
    assert set(names) >= {"claude", "ollama", "gemini"}


# ---------------------------------------------------------------------------
# TP-PR-008 — Fresh ProviderRegistry has exactly the three built-in providers
# ---------------------------------------------------------------------------


def test_fresh_instance_has_three_providers():
    """TP-PR-008: New ProviderRegistry always starts with claude/ollama/gemini."""
    registry = _make_fresh_registry()
    assert set(registry.registered_names) == {"claude", "ollama", "gemini"}


# ---------------------------------------------------------------------------
# Thread safety smoke test
# ---------------------------------------------------------------------------


def test_concurrent_register_and_get_do_not_raise():
    """Concurrent register + get_provider calls must not raise errors."""
    import threading

    class DummyProvider(BaseProvider):
        def generate(self, messages, system, *, session_id=None):
            return "ok"

        async def stream(self, messages, system, *, session_id=None):
            yield "data: ok\n\n"
            yield "data: [DONE]\n\n"

        def supports_vision(self):
            return False

    errors: list = []
    registry = _make_fresh_registry()

    def worker(i: int):
        try:
            registry.register(f"dummy_{i}", DummyProvider)
            registry.get_provider(f"dummy_{i}")
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == [], f"Thread safety errors: {errors}"
