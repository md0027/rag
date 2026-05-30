"""
ollama_provider.py — OllamaProvider: local Ollama REST API backend (US_025).

Implements the BaseProvider interface (EP-005) by calling the Ollama REST API
at ``POST /api/chat``.  Uses ``httpx`` (already a project dependency) for the
synchronous HTTP call, avoiding an extra dependency.

Ollama REST API reference: https://github.com/ollama/ollama/blob/main/docs/api.md#generate-a-chat-completion

Configuration (read from ``get_settings()``)::

    OLLAMA_BASE_URL   Base URL of the Ollama server (default: http://localhost:11434)
    OLLAMA_MODEL      Model tag to use for generation (default: llama3.2)
"""

import logging
from typing import Optional

import httpx

from base_provider import BaseProvider
from config import get_settings

logger = logging.getLogger(__name__)


def _extract_text(content: str | list) -> str:
    """Return plain text from a message content field.

    Handles both plain-string content and the Anthropic-style list-of-blocks
    format so that callers do not need to pre-process message dicts.
    """
    if isinstance(content, str):
        return content
    # list[dict] — take the first text block
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text":
            return block["text"]
    return ""


class OllamaProvider(BaseProvider):
    """Provider that calls a locally-running Ollama server via its REST API.

    Vision is not supported; ``supports_vision()`` always returns ``False``.
    The ``stream()`` method is a non-streaming SSE wrapper over ``generate()``
    because Ollama streaming requires a different response-parsing loop that is
    out of scope for this story.
    """

    def __init__(self) -> None:
        settings = get_settings()
        self._base_url: str = settings.ollama_base_url.rstrip("/")
        self._model: str = settings.ollama_model

    # ------------------------------------------------------------------
    # BaseProvider interface
    # ------------------------------------------------------------------

    def supports_vision(self) -> bool:
        """OllamaProvider does not support image content blocks."""
        return False

    def generate(
        self,
        messages: list[dict],
        system: str,
        *,
        session_id: Optional[str] = None,
    ) -> str:
        """Send messages to Ollama ``POST /api/chat`` and return the response text.

        Args:
            messages:   Anthropic-format message list for the current turn.
            system:     System prompt string prepended as a ``system`` role message.
            session_id: Ignored by this provider (no session memory implemented).

        Returns:
            The model's response as a plain string.

        Raises:
            ConnectionError: If the Ollama server is unreachable.
            ValueError:      If the requested model is not pulled on the server (404).
        """
        ollama_messages: list[dict] = [{"role": "system", "content": system}]
        for msg in messages:
            ollama_messages.append(
                {"role": msg["role"], "content": _extract_text(msg.get("content", ""))}
            )

        try:
            response = httpx.post(
                f"{self._base_url}/api/chat",
                json={"model": self._model, "messages": ollama_messages, "stream": False},
                timeout=60.0,
            )
        except httpx.ConnectError as exc:
            raise ConnectionError(
                f"Ollama server unreachable at {self._base_url}"
            ) from exc

        if response.status_code == 404:
            raise ValueError(f"Ollama model not found: {self._model}")

        response.raise_for_status()
        return response.json()["message"]["content"]

    async def stream(
        self,
        messages: list[dict],
        system: str,
        *,
        session_id: Optional[str] = None,
    ):
        """Non-streaming SSE wrapper: calls ``generate()`` and yields the full response.

        Emits a single ``data: <text>\\n\\n`` event followed by ``data: [DONE]\\n\\n``.
        """
        text = self.generate(messages, system, session_id=session_id)
        escaped = text.replace(chr(10), chr(92) + "n")
        yield f"data: {escaped}\n\n"
        yield "data: [DONE]\n\n"
