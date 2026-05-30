"""
provider_registry.py — Thread-safe runtime provider registry (US_025, EP-005).

Implements the Strategy pattern: callers obtain a ``BaseProvider`` instance by
name without knowing the concrete class, enabling provider switching without
touching retrieval code, routers, or the frontend.

Pre-populated registry::

    "claude"  → ClaudeProvider   (Anthropic, vision-capable)
    "ollama"  → OllamaProvider   (local Ollama server, no vision)
    "gemini"  → GeminiProvider   (Google Gemini, vision-capable)

Extensibility (AC-5, NFR-013)::

    # In application startup or a plugin file:
    from provider_registry import registry
    from my_provider import MyProvider
    registry.register("my", MyProvider)
    # Now registry.get_provider("my") returns a MyProvider instance.
    # No other file needs to change.
"""

import logging
import threading

from base_provider import BaseProvider
from claude_provider import ClaudeProvider
from gemini_provider import GeminiProvider
from ollama_provider import OllamaProvider

logger = logging.getLogger(__name__)

# ── Internal type alias ───────────────────────────────────────────────────────
_ProviderClass = type[BaseProvider]


class ProviderRegistry:
    """Thread-safe registry mapping provider names to their concrete classes.

    Instances are created on demand via ``get_provider(name)``; the registry
    stores *classes*, not singleton instances, so each caller receives a fresh
    provider object (stateless call pattern).
    """

    def __init__(self) -> None:
        self._registry: dict[str, _ProviderClass] = {
            "claude": ClaudeProvider,
            "ollama": OllamaProvider,
            "gemini": GeminiProvider,
        }
        self._lock = threading.Lock()

    def register(self, name: str, provider_class: _ProviderClass) -> None:
        """Register a new provider class under *name*.

        Thread-safe: concurrent calls to ``register`` and ``get_provider`` are
        serialised by the internal lock.

        Args:
            name:           Lookup key (e.g. ``"my_custom"``).
            provider_class: A class that is a subclass of ``BaseProvider``.
        """
        if not (isinstance(provider_class, type) and issubclass(provider_class, BaseProvider)):
            raise TypeError(
                f"provider_class must be a subclass of BaseProvider, got {provider_class!r}"
            )
        with self._lock:
            self._registry[name] = provider_class
            logger.info("ProviderRegistry: registered provider '%s'", name)

    def get_provider(self, name: str) -> BaseProvider:
        """Instantiate and return a provider by name.

        Args:
            name: Registered provider key (e.g. ``"claude"``, ``"ollama"``).

        Returns:
            A fresh ``BaseProvider`` instance.

        Raises:
            ValueError: If *name* is not registered.
        """
        with self._lock:
            provider_class = self._registry.get(name)

        if provider_class is None:
            raise ValueError(f"Unknown provider: {name}")

        return provider_class()

    @property
    def registered_names(self) -> list[str]:
        """Return the sorted list of currently registered provider names."""
        with self._lock:
            return sorted(self._registry.keys())


# ── Module-level singleton ────────────────────────────────────────────────────

registry: ProviderRegistry = ProviderRegistry()
"""Global registry instance.  Import and use directly::

    from provider_registry import registry
    provider = registry.get_provider("claude")
"""
