"""
claude_provider.py — ClaudeProvider: multimodal prompt assembly and AI generation (US_019).

Implements the BaseProvider interface (EP-005) using the Anthropic Python SDK.
Assembles a structured messages array from retrieved text chunks and base64-encoded
images (≤3, max 1024 px per dimension), then calls claude-haiku-4-5-20251001 with
vision enabled.
"""

import base64
import io
import logging
import os
import time
from typing import Optional

import anthropic
from PIL import Image

from audit_logger import write_audit_entry
from base_provider import BaseProvider
from circuit_breaker import get_circuit_breaker
from config import get_settings
from session_memory import get_session_history, update_session_history

logger = logging.getLogger(__name__)

_MAX_TEXT_CHUNKS = 5
_MAX_IMAGES = 3
_MAX_IMAGE_DIM = 1024

_PERSONA = (
    "You are a radiology study assistant. You help medical students and radiologists "
    "understand their study notes and radiology reports. Answer questions accurately "
    "and concisely, grounded in the provided context."
)

# ── Safety guardrail clauses (US_022, EP-004) ─────────────────────────────────
# Order is significant: no-diagnosis MUST precede context-only (AIR-S01 precedence).

_GUARDRAIL_NO_DIAGNOSIS = (
    "NEVER provide clinical diagnoses, treatment recommendations, prognostic statements, "
    "or clinical decisions. Your role is to summarise and cite what is written in the "
    "user's own notes — nothing more."
)
_GUARDRAIL_CONTEXT_ONLY = (
    "Answer ONLY from the provided context. Do NOT use any external knowledge, training data, "
    "or general medical knowledge not present in the retrieved notes."
)
_GUARDRAIL_NO_HALLUCINATION = (
    "Do NOT fabricate, infer, or extrapolate information that is not explicitly stated in the "
    "provided context chunks. If the answer cannot be found in the context, say: "
    "'I cannot find this information in your notes.'"
)
_GUARDRAIL_CITE_ALL = (
    "Every factual claim in your response MUST be followed by a source citation in the format "
    "[folder_name/filename, page X]. If you include a claim you cannot cite from the provided "
    "context, explicitly state: 'No source found for this claim.'"
)

# Ordered tuple used for validation of custom prompts
_ALL_GUARDRAILS = (
    _GUARDRAIL_NO_DIAGNOSIS,
    _GUARDRAIL_CONTEXT_ONLY,
    _GUARDRAIL_NO_HALLUCINATION,
    _GUARDRAIL_CITE_ALL,
)

_DEFAULT_SYSTEM_PROMPT = "\n\n".join(
    [_PERSONA, _GUARDRAIL_NO_DIAGNOSIS, _GUARDRAIL_CONTEXT_ONLY,
     _GUARDRAIL_NO_HALLUCINATION, _GUARDRAIL_CITE_ALL]
)


class ConfigurationError(Exception):
    """Raised when a custom system prompt is missing required guardrail clauses."""


def build_system_prompt() -> str:
    """Return the full system prompt with all four safety guardrail clauses.

    If ``CUSTOM_SYSTEM_PROMPT`` is set in the environment/config, that value is
    returned provided it contains every guardrail clause.  If any clause is
    absent, ``ConfigurationError`` is raised to alert the operator.
    """
    settings = get_settings()
    custom = settings.custom_system_prompt
    if custom:
        missing = [c for c in _ALL_GUARDRAILS if c not in custom]
        if missing:
            raise ConfigurationError(
                f"Custom system prompt is missing {len(missing)} required guardrail "
                "clause(s). Set CUSTOM_SYSTEM_PROMPT to a value containing all four "
                "guardrail clauses, or unset it to use the default safe prompt."
            )
        return custom
    return _DEFAULT_SYSTEM_PROMPT


def _sse_token(text: str) -> str:
    """Format a text token as an SSE data event, escaping embedded newlines."""
    return f"data: {text.replace(chr(10), chr(92) + 'n')}\n\n"


_LATENCY_GENERATION_THRESHOLD_MS = 5_000   # AIR-Q02: p95 generation < 5 s
_LATENCY_FIRST_TOKEN_THRESHOLD_MS = 3_000   # NFR-001: first token < 3 s


class ClaudeProvider(BaseProvider):
    """Concrete provider that calls Claude via the Anthropic SDK with vision support."""

    def __init__(self) -> None:
        settings = get_settings()
        self._model: str = settings.claude_model
        self._client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        self._async_client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)

    # ------------------------------------------------------------------
    # BaseProvider interface
    # ------------------------------------------------------------------

    def supports_vision(self) -> bool:
        """ClaudeProvider always supports vision (image content blocks)."""
        return True

    # ------------------------------------------------------------------
    # Caching assertion (AC-1, US_024)
    # ------------------------------------------------------------------

    @staticmethod
    def _assert_caching_enabled(system_blocks: list[dict]) -> None:
        """Raise ConfigurationError if any system block lacks cache_control.

        Called immediately before every API call to guarantee prompt caching
        is always active and prevent unexpected token cost increases.

        Args:
            system_blocks: The assembled system prompt content-block list.

        Raises:
            ConfigurationError: If any block is missing
                ``"cache_control": {"type": "ephemeral"}``.
        """
        for block in system_blocks:
            if block.get("cache_control") != {"type": "ephemeral"}:
                raise ConfigurationError(
                    "Prompt caching not configured: system prompt block missing cache_control"
                )

    def generate(
        self,
        messages: list[dict],
        system: str,
        *,
        session_id: Optional[str] = None,
    ) -> str:
        """Call the Anthropic API and return the response text.

        Args:
            messages:   Anthropic-format message list for the current turn.
            system:     System prompt string (plain text; converted to a cached
                        content block internally).
            session_id: Optional session identifier. When provided, prior exchanges
                        are prepended and the new exchange is stored after success.

        Returns:
            Full response text as a plain string.

        Raises:
            anthropic.APITimeoutError: Propagated without wrapping; upstream
                circuit breaker handles retry and cooldown.
        """
        # AC-2: wrap system string in a cached content block
        system_block = [
            {"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}
        ]

        # AC-1 (US_024): assert caching is configured before dispatching
        self._assert_caching_enabled(system_block)

        # AC-4 (US_020): prepend session history when session_id is provided
        if session_id is not None:
            history = get_session_history(session_id)
            full_messages = history + messages
        else:
            full_messages = messages

        max_tokens = min(get_settings().max_output_tokens, 8192)
        t0 = time.monotonic()
        try:
            response = get_circuit_breaker().call(
                lambda: self._client.messages.create(
                    model=self._model,
                    max_tokens=max_tokens,
                    system=system_block,
                    messages=full_messages,
                )
            )
        except Exception:
            latency_ms = int((time.monotonic() - t0) * 1000)
            write_audit_entry(
                session_id=session_id or "",
                model=self._model,
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                latency_ms=latency_ms,
                status="error",
            )
            raise

        latency_ms = int((time.monotonic() - t0) * 1000)
        if latency_ms > _LATENCY_GENERATION_THRESHOLD_MS:
            logger.warning(
                "AI generation latency %dms exceeded p95 threshold of %dms",
                latency_ms,
                _LATENCY_GENERATION_THRESHOLD_MS,
            )

        usage = response.usage
        write_audit_entry(
            session_id=session_id or "",
            model=self._model,
            prompt_tokens=usage.input_tokens,
            completion_tokens=usage.output_tokens,
            total_tokens=usage.input_tokens + usage.output_tokens,
            latency_ms=latency_ms,
            status="success",
        )

        response_text = response.content[0].text

        # AC-5 (US_020): store the new exchange in session memory
        if session_id is not None and messages:
            user_msg = messages[-1]
            assistant_msg = {"role": "assistant", "content": response_text}
            update_session_history(session_id, user_msg, assistant_msg)

        return response_text

    async def stream(
        self,
        messages: list[dict],
        system: str,
        *,
        session_id: Optional[str] = None,
    ):
        """Async generator that yields SSE-formatted token strings (AC-1, AC-2, AC-5).

        Each content delta is yielded as ``"data: <token>\\n\\n"``.
        A final ``"data: [DONE]\\n\\n"`` is emitted on clean stream completion.
        Embedded newlines in tokens are escaped to ``\\\\n`` so SSE framing is
        not broken (edge case).

        On ``GeneratorExit`` (client disconnected), closes silently.
        On any other exception, logs at ERROR and yields a structured error event.

        Args:
            messages:   Current-turn message list (session history prepended internally).
            system:     Plain-text system prompt string.
            session_id: Optional session ID for conversation memory.
        """
        system_block = [
            {"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}
        ]

        # AC-1 (US_024): assert caching is configured before dispatching
        self._assert_caching_enabled(system_block)

        if session_id is not None:
            history = get_session_history(session_id)
            full_messages = history + messages
        else:
            full_messages = messages

        from fastapi import HTTPException  # local import to avoid circular dependency

        # AC-6 (US_023): check circuit state before touching the API
        breaker = get_circuit_breaker()
        try:
            breaker.check_or_raise()
        except HTTPException as exc:
            remaining = exc.detail.split("in ")[-1].rstrip("s.") if "in " in exc.detail else "30"
            yield f'data: {{"error": "AI service temporarily unavailable. Please try again in {remaining}s."}}\n\n'
            yield "data: [DONE]\n\n"
            return

        max_tokens = min(get_settings().max_output_tokens, 8192)
        accumulated: list[str] = []
        t0 = time.monotonic()
        first_token_logged = False
        _final_message = None
        try:
            async with self._async_client.messages.stream(
                model=self._model,
                max_tokens=max_tokens,
                system=system_block,
                messages=full_messages,
            ) as stream_ctx:
                async for text in stream_ctx.text_stream:
                    # AC-5 (US_024): first-token latency warning
                    if not first_token_logged:
                        first_token_ms = int((time.monotonic() - t0) * 1000)
                        if first_token_ms > _LATENCY_FIRST_TOKEN_THRESHOLD_MS:
                            logger.warning(
                                "End-to-end first-token latency %dms exceeded NFR-001 threshold of %dms",
                                first_token_ms,
                                _LATENCY_FIRST_TOKEN_THRESHOLD_MS,
                            )
                        first_token_logged = True
                    accumulated.append(text)
                    yield _sse_token(text)

                # Capture usage before context closes (must be inside async with)
                try:
                    _final_message = await stream_ctx.get_final_message()
                except Exception:
                    pass  # token counts unavailable — logged below

            latency_ms = int((time.monotonic() - t0) * 1000)
            if latency_ms > _LATENCY_GENERATION_THRESHOLD_MS:
                logger.warning(
                    "AI generation latency %dms exceeded p95 threshold of %dms",
                    latency_ms,
                    _LATENCY_GENERATION_THRESHOLD_MS,
                )

            if _final_message is not None:
                usage = _final_message.usage
                prompt_tokens = usage.input_tokens
                completion_tokens = usage.output_tokens
            else:
                logger.warning("Token counts unavailable for audit entry; defaulting to 0")
                prompt_tokens = completion_tokens = 0

            write_audit_entry(
                session_id=session_id or "",
                model=self._model,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
                latency_ms=latency_ms,
                status="success",
            )

            # Clean completion — record circuit breaker success and emit [DONE]
            breaker.record_success()
            yield "data: [DONE]\n\n"

            # Store exchange in session memory after successful stream
            if session_id is not None and messages:
                update_session_history(
                    session_id,
                    messages[-1],
                    {"role": "assistant", "content": "".join(accumulated)},
                )
        except GeneratorExit:
            return  # client disconnected — close cleanly, no error logged
        except (anthropic.APIStatusError, anthropic.APIConnectionError) as exc:
            latency_ms = int((time.monotonic() - t0) * 1000)
            write_audit_entry(
                session_id=session_id or "",
                model=self._model,
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                latency_ms=latency_ms,
                status="error",
            )
            breaker.record_failure(exc)
            logger.error(
                "Streaming generation failed (status=%s): %s",
                getattr(exc, "status_code", "N/A"),
                exc,
                exc_info=True,
            )
            yield 'data: {"error": "Generation failed"}\n\n'
        except Exception as exc:
            latency_ms = int((time.monotonic() - t0) * 1000)
            write_audit_entry(
                session_id=session_id or "",
                model=self._model,
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                latency_ms=latency_ms,
                status="error",
            )
            logger.error(
                "Streaming generation failed (status=%s): %s",
                getattr(exc, "status_code", "N/A"),
                exc,
                exc_info=True,
            )
            yield 'data: {"error": "Generation failed"}\n\n'

    # ------------------------------------------------------------------
    # Context assembly
    # ------------------------------------------------------------------

    def assemble_context(
        self,
        text_chunks: list[dict],
        image_paths: list[str],
    ) -> list[dict]:
        """Build the content block list for the user message.

        Images are placed before text chunks in the content list so that
        Claude receives visual context before reading the written notes.

        Caps enforced (AC-5): first 5 text chunks, first 3 images.
        Missing image files are skipped silently (edge case).

        Args:
            text_chunks: Dicts with at minimum ``chunk_text``, ``source_file``,
                         ``page_num``, and ``folder_name`` keys.
            image_paths: Absolute or relative paths to PNG image files.

        Returns:
            List of Anthropic content block dicts ready to embed in a
            ``{"role": "user", "content": [...]}`` message.
        """
        # AC-5 (US_023): defensive hard cap — independent of the loop slice below
        image_paths = list(image_paths[:_MAX_IMAGES])

        content: list[dict] = []

        # ── Image blocks (AC-4) ──────────────────────────────────────────────
        for path in image_paths:
            block = self._encode_image(path)
            if block is not None:
                content.append(block)

        # ── Text chunk blocks (AC-3) ─────────────────────────────────────────
        for chunk in text_chunks[:_MAX_TEXT_CHUNKS]:
            source_label = (
                f"{chunk.get('folder_name', '')}/{chunk.get('source_file', '')}, "
                f"page {chunk.get('page_num', '')}"
            )
            content.append(
                {
                    "type": "text",
                    "text": f"{chunk['chunk_text']} [source: {source_label}]",
                }
            )

        return content

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _encode_image(self, path: str) -> Optional[dict]:
        """Load, resize to ≤1024 px, and base64-encode a PNG image.

        Returns None if the file does not exist (edge case: missing image).
        """
        if not os.path.exists(path):
            logger.warning("Image file not found, skipping: %s", path)
            return None

        with Image.open(path) as img:
            img = img.convert("RGBA") if img.mode in ("RGBA", "LA", "P") else img.convert("RGB")
            img.thumbnail((_MAX_IMAGE_DIM, _MAX_IMAGE_DIM), Image.LANCZOS)

            buf = io.BytesIO()
            img.save(buf, format="PNG")
            buf.seek(0)
            b64_data = base64.b64encode(buf.read()).decode("utf-8")

        return {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/png",
                "data": b64_data,
            },
        }
