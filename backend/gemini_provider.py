"""
gemini_provider.py — GeminiProvider: Google Gemini SDK backend (US_025).

Implements the BaseProvider interface (EP-005) using the ``google-generativeai``
Python SDK.  Supports vision (``supports_vision()`` returns ``True``) though image
content is not yet wired into the message conversion helper — that is left for a
follow-up multimodal story.

Configuration (read from ``get_settings()``)::

    GEMINI_API_KEY   Google AI Studio API key (required)
    GEMINI_MODEL     Model name (default: gemini-1.5-flash)
"""

import logging
from typing import Optional

from config import get_settings
from base_provider import BaseProvider

logger = logging.getLogger(__name__)


def _messages_to_prompt(messages: list[dict], system: str) -> str:
    """Flatten Anthropic-format messages into a single Gemini prompt string.

    Gemini's ``generate_content`` accepts either a plain string or a structured
    ``Content`` list.  For simplicity this implementation concatenates the
    system prompt and each turn into a readable string.  A future story can
    migrate to the structured ``ChatSession`` API for multi-turn history.
    """
    parts: list[str] = [f"[SYSTEM]\n{system}"]
    for msg in messages:
        role = msg.get("role", "user").upper()
        content = msg.get("content", "")
        if isinstance(content, list):
            # Extract text blocks; skip image blocks (not yet supported)
            text = " ".join(
                block["text"]
                for block in content
                if isinstance(block, dict) and block.get("type") == "text"
            )
        else:
            text = str(content)
        parts.append(f"[{role}]\n{text}")
    return "\n\n".join(parts)


class GeminiProvider(BaseProvider):
    """Provider that calls Google Gemini via the ``google-generativeai`` SDK.

    Vision is supported by Gemini 1.5 models; image conversion for multi-modal
    prompts is deferred to a future story.  ``supports_vision()`` returns ``True``
    to signal that the model is capable even if context assembly does not yet
    send image blocks.

    Raises ``ValueError("GEMINI_API_KEY not configured")`` at instantiation time
    if the API key is absent so the failure is discovered at startup rather than
    on the first request.
    """

    def __init__(self) -> None:
        settings = get_settings()
        if not settings.gemini_api_key:
            raise ValueError("GEMINI_API_KEY not configured")

        # Import lazily so the package import error is localised to this provider
        try:
            import google.generativeai as genai  # type: ignore[import-untyped]
        except ImportError as exc:
            raise ImportError(
                "google-generativeai is not installed. "
                "Run: pip install google-generativeai"
            ) from exc

        genai.configure(api_key=settings.gemini_api_key)
        self._genai = genai
        self._model_name: str = settings.gemini_model
        self._model = genai.GenerativeModel(self._model_name)

    # ------------------------------------------------------------------
    # BaseProvider interface
    # ------------------------------------------------------------------

    def supports_vision(self) -> bool:
        """Gemini 1.5 models support image content; returns True."""
        return True

    def generate(
        self,
        messages: list[dict],
        system: str,
        *,
        session_id: Optional[str] = None,
    ) -> str:
        """Call Gemini ``generate_content`` and return the response text.

        Args:
            messages:   Anthropic-format message list for the current turn.
            system:     System prompt string.
            session_id: Ignored by this provider (no session memory).

        Returns:
            The model's response as a plain string.
        """
        prompt = _messages_to_prompt(messages, system)
        response = self._model.generate_content(prompt)
        return response.text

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
