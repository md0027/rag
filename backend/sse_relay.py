"""
sse_relay.py — Generic SSE token relay for BaseProvider streams (US_026).

Implements AC-3 and AC-4: a single async generator function that relays tokens
from *any* ``BaseProvider.stream()`` iterator to a FastAPI ``StreamingResponse``,
with no provider-specific branching and no buffering between token receipt and
yield (NFR-004: ≤ 200ms delivery latency).

Error handling (edge case — provider stream raises mid-relay):
    - Yields  ``data: {"error":"Stream interrupted"}\\n\\n``
    - Yields  ``data: [DONE]\\n\\n``
    - Exits the generator cleanly (no exception propagated to StreamingResponse)
"""

import json
import logging
from typing import AsyncGenerator

from base_provider import BaseProvider

logger = logging.getLogger(__name__)


async def stream_provider_response(
    provider: BaseProvider,
    messages: list[dict],
    system: str,
) -> AsyncGenerator[str, None]:
    """Relay tokens from ``provider.stream()`` to an SSE ``StreamingResponse``.

    Each chunk received from the provider is immediately yielded as a
    ``data: {chunk}\\n\\n`` SSE event — no buffering, batching, or sleep is
    introduced (AC-4, NFR-004).

    A zero-length token yields ``data: \\n\\n`` (still valid SSE; React EventSource
    receives an empty data event and ignores it).

    Args:
        provider: Any concrete ``BaseProvider`` subclass (Claude, Ollama, Gemini).
        messages: Anthropic-format message list for the current conversation turn.
        system:   System prompt string passed to the provider.

    Yields:
        SSE-formatted strings: ``"data: {chunk}\\n\\n"`` per token,
        ending with ``"data: [DONE]\\n\\n"`` emitted by the provider itself,
        or an error event + ``[DONE]`` on exception.
    """
    try:
        async for chunk in provider.stream(messages, system):
            # AC-4: yield immediately — no buffering
            yield chunk
    except Exception as exc:
        logger.error(
            "SSE relay: provider stream raised an exception: %s",
            exc,
            exc_info=True,
        )
        error_payload = json.dumps({"error": "Stream interrupted"})
        yield f"data: {error_payload}\n\n"
        yield "data: [DONE]\n\n"
