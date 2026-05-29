"""
base_provider.py — Abstract base class for AI generation providers (EP-005).

Defines the contract that all concrete provider implementations must satisfy,
enabling the RAG pipeline to swap model backends without changing call sites.
"""

from abc import ABC, abstractmethod
from typing import AsyncIterator, Optional


class BaseProvider(ABC):
    """Abstract interface for an AI generation backend."""

    @abstractmethod
    def generate(
        self,
        messages: list[dict],
        system: str,
        *,
        session_id: Optional[str] = None,
    ) -> str:
        """Send a structured messages list to the model and return the response text.

        Args:
            messages:   List of Anthropic-format message dicts for the current turn.
            system:     System prompt string establishing the model's persona/role.
            session_id: Optional session identifier. When provided, prior exchanges
                        are prepended to messages and the response is stored in memory.

        Returns:
            The model's response as a plain string.
        """

    @abstractmethod
    async def stream(
        self,
        messages: list[dict],
        system: str,
        *,
        session_id: Optional[str] = None,
    ) -> AsyncIterator[str]:
        """Async generator that yields SSE-formatted token strings.

        Args:
            messages:   List of Anthropic-format message dicts for the current turn.
            system:     System prompt string.
            session_id: Optional session identifier for conversation memory.

        Yields:
            SSE ``data:`` event strings (e.g. ``"data: token\\n\\n"``).
            A final ``"data: [DONE]\\n\\n"`` is yielded on clean completion.
        """

    @abstractmethod
    def supports_vision(self) -> bool:
        """Return True if the provider can process image content blocks."""
