"""
test_claude_provider.py — Unit tests for backend/base_provider.py and backend/claude_provider.py (US_019).

Strategy:
  - BaseProvider: structural/ABC enforcement checks only.
  - ClaudeProvider: get_settings and anthropic.Anthropic patched; no .env or HTTP calls needed.
  - assemble_context: real Pillow calls with in-memory synthetic PNG images.
  - generate: mock SDK client with controlled return values.

Coverage:
  TC-001  BaseProvider cannot be instantiated directly (ABC)
  TC-002  ClaudeProvider is instance of BaseProvider
  TC-003  supports_vision returns True
  TC-004  generate calls SDK with correct arguments
  TC-005  generate returns response.content[0].text
  TC-006  generate propagates APITimeoutError without wrapping
  TC-007  assemble_context text block format matches AC-3
  TC-008  assemble_context caps at 5 text chunks
  TC-009  assemble_context caps at 3 image paths
  TC-010  assemble_context skips missing image files silently
  TC-011  assemble_context image block has correct structure
  TC-012  assemble_context resizes image > 1024px
  TC-013  assemble_context leaves image ≤ 1024px unchanged
  TC-014  assemble_context images come before text blocks
  TC-015  assemble_context both inputs empty → []
  TC-016  assemble_context zero images → all text blocks
  TC-017  config claude_model default value
"""

import base64
import io
import os
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from PIL import Image

from base_provider import BaseProvider
from claude_provider import ClaudeProvider

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_FAKE_SETTINGS = SimpleNamespace(
    anthropic_api_key="sk-ant-test",
    claude_model="claude-haiku-4-5-20251001",
)


def _make_png_bytes(width: int, height: int, color=(200, 100, 50)) -> bytes:
    """Return in-memory PNG bytes for a solid-colour image."""
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _decode_b64_image(b64_str: str) -> Image.Image:
    """Decode a base64 PNG string back to a Pillow Image."""
    return Image.open(io.BytesIO(base64.b64decode(b64_str)))


def _make_provider() -> ClaudeProvider:
    """Instantiate ClaudeProvider with all external dependencies mocked."""
    with patch("claude_provider.get_settings", return_value=_FAKE_SETTINGS), \
         patch("claude_provider.anthropic.Anthropic"), \
         patch("claude_provider.anthropic.AsyncAnthropic"):
        return ClaudeProvider()


def _chunk(text="Finding: normal.", source="report.pdf", page=3,
           section="FINDINGS", folder="anatomy"):
    return {
        "chunk_text": text,
        "source_file": source,
        "page_num": page,
        "section": section,
        "folder_name": folder,
    }


# ---------------------------------------------------------------------------
# TC-001 — BaseProvider cannot be instantiated
# ---------------------------------------------------------------------------


def test_base_provider_cannot_be_instantiated():
    """TC-001: BaseProvider is abstract; direct instantiation raises TypeError."""
    with pytest.raises(TypeError):
        BaseProvider()  # type: ignore[abstract]


# ---------------------------------------------------------------------------
# TC-002 — ClaudeProvider is a BaseProvider
# ---------------------------------------------------------------------------


def test_claude_provider_is_instance_of_base_provider():
    """TC-002: isinstance(provider, BaseProvider) is True."""
    provider = _make_provider()
    assert isinstance(provider, BaseProvider)


# ---------------------------------------------------------------------------
# TC-003 — supports_vision
# ---------------------------------------------------------------------------


def test_supports_vision_returns_true():
    """TC-003: ClaudeProvider.supports_vision() returns True."""
    provider = _make_provider()
    assert provider.supports_vision() is True


# ---------------------------------------------------------------------------
# TC-004 — generate calls SDK with correct args
# ---------------------------------------------------------------------------


def test_generate_calls_sdk_with_correct_args():
    """TC-004: messages.create called with model, max_tokens=8192, system, messages."""
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.content = [MagicMock(text="Answer text")]
    mock_client.messages.create.return_value = mock_response

    with patch("claude_provider.get_settings", return_value=_FAKE_SETTINGS), \
         patch("claude_provider.anthropic.Anthropic", return_value=mock_client), \
         patch("claude_provider.anthropic.AsyncAnthropic"):
        provider = ClaudeProvider()

    messages = [{"role": "user", "content": [{"type": "text", "text": "Question?"}]}]
    system = "You are a radiology assistant."
    provider.generate(messages, system)

    expected_system_block = [
        {"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}
    ]
    mock_client.messages.create.assert_called_once_with(
        model="claude-haiku-4-5-20251001",
        max_tokens=8192,
        system=expected_system_block,
        messages=messages,
    )


# ---------------------------------------------------------------------------
# TC-005 — generate returns response text
# ---------------------------------------------------------------------------


def test_generate_returns_response_text():
    """TC-005: generate returns response.content[0].text as a string."""
    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.content = [MagicMock(text="Radiology finding: no abnormalities.")]
    mock_client.messages.create.return_value = mock_response

    with patch("claude_provider.get_settings", return_value=_FAKE_SETTINGS), \
         patch("claude_provider.anthropic.Anthropic", return_value=mock_client), \
         patch("claude_provider.anthropic.AsyncAnthropic"):
        provider = ClaudeProvider()

    result = provider.generate([], "system prompt")
    assert result == "Radiology finding: no abnormalities."


# ---------------------------------------------------------------------------
# TC-006 — generate propagates APITimeoutError
# ---------------------------------------------------------------------------


def test_generate_propagates_api_timeout_error():
    """TC-006: SDK APITimeoutError is not caught; propagates to caller."""
    import anthropic as _anthropic

    mock_client = MagicMock()
    # APITimeoutError(request=...) — construct with a minimal mock request
    mock_request = MagicMock()
    timeout_error = _anthropic.APITimeoutError(request=mock_request)
    mock_client.messages.create.side_effect = timeout_error

    with patch("claude_provider.get_settings", return_value=_FAKE_SETTINGS), \
         patch("claude_provider.anthropic.Anthropic", return_value=mock_client), \
         patch("claude_provider.anthropic.AsyncAnthropic"):
        provider = ClaudeProvider()

    with pytest.raises(_anthropic.APITimeoutError):
        provider.generate([], "system")


# ---------------------------------------------------------------------------
# TC-007 — assemble_context text block format
# ---------------------------------------------------------------------------


def test_assemble_context_text_block_format():
    """TC-007: Text chunks formatted as 'chunk [source: folder/file, page N]'."""
    provider = _make_provider()
    chunk = _chunk("Dense opacity noted.", "chest.pdf", 2, "IMPRESSION", "thorax")
    blocks = provider.assemble_context([chunk], [])

    assert len(blocks) == 1
    assert blocks[0]["type"] == "text"
    assert blocks[0]["text"] == "Dense opacity noted. [source: thorax/chest.pdf, page 2]"


# ---------------------------------------------------------------------------
# TC-008 — assemble_context caps at 5 text chunks
# ---------------------------------------------------------------------------


def test_assemble_context_text_cap_enforced():
    """TC-008: 7 input chunks → only 5 text blocks returned."""
    provider = _make_provider()
    chunks = [_chunk(f"chunk {i}", f"{i}.pdf") for i in range(7)]
    blocks = provider.assemble_context(chunks, [])
    assert len(blocks) == 5


# ---------------------------------------------------------------------------
# TC-009 — assemble_context caps at 3 images
# ---------------------------------------------------------------------------


def test_assemble_context_image_cap_enforced(tmp_path):
    """TC-009: 5 image paths supplied → only 3 image blocks in output."""
    provider = _make_provider()
    paths = []
    for i in range(5):
        p = tmp_path / f"img{i}.png"
        p.write_bytes(_make_png_bytes(64, 64))
        paths.append(str(p))

    blocks = provider.assemble_context([], paths)
    image_blocks = [b for b in blocks if b["type"] == "image"]
    assert len(image_blocks) == 3


# ---------------------------------------------------------------------------
# TC-010 — assemble_context skips missing images
# ---------------------------------------------------------------------------


def test_assemble_context_missing_image_skipped():
    """TC-010: Nonexistent path is skipped silently; no exception raised."""
    provider = _make_provider()
    blocks = provider.assemble_context([], ["/nonexistent/path/image.png"])
    assert blocks == []


# ---------------------------------------------------------------------------
# TC-011 — assemble_context image block structure
# ---------------------------------------------------------------------------


def test_assemble_context_image_block_structure(tmp_path):
    """TC-011: Image block has correct Anthropic vision content block structure."""
    provider = _make_provider()
    p = tmp_path / "test.png"
    p.write_bytes(_make_png_bytes(100, 100))

    blocks = provider.assemble_context([], [str(p)])
    assert len(blocks) == 1
    b = blocks[0]
    assert b["type"] == "image"
    assert b["source"]["type"] == "base64"
    assert b["source"]["media_type"] == "image/png"
    assert isinstance(b["source"]["data"], str)
    assert len(b["source"]["data"]) > 0


# ---------------------------------------------------------------------------
# TC-012 — assemble_context resizes large image
# ---------------------------------------------------------------------------


def test_assemble_context_image_resized_if_over_1024(tmp_path):
    """TC-012: 2048×2048 PNG is downsampled so max dimension ≤ 1024."""
    provider = _make_provider()
    p = tmp_path / "large.png"
    p.write_bytes(_make_png_bytes(2048, 2048))

    blocks = provider.assemble_context([], [str(p)])
    assert len(blocks) == 1

    img = _decode_b64_image(blocks[0]["source"]["data"])
    assert img.width <= 1024
    assert img.height <= 1024


# ---------------------------------------------------------------------------
# TC-013 — assemble_context does not upscale small image
# ---------------------------------------------------------------------------


def test_assemble_context_image_not_resized_if_small(tmp_path):
    """TC-013: 256×256 PNG passes through unchanged (thumbnail is no-op)."""
    provider = _make_provider()
    p = tmp_path / "small.png"
    p.write_bytes(_make_png_bytes(256, 256))

    blocks = provider.assemble_context([], [str(p)])
    img = _decode_b64_image(blocks[0]["source"]["data"])
    assert img.width == 256
    assert img.height == 256


# ---------------------------------------------------------------------------
# TC-014 — images before text blocks
# ---------------------------------------------------------------------------


def test_assemble_context_images_before_text(tmp_path):
    """TC-014: Image blocks precede text blocks in the returned list."""
    provider = _make_provider()
    p = tmp_path / "img.png"
    p.write_bytes(_make_png_bytes(64, 64))
    chunks = [_chunk()]

    blocks = provider.assemble_context(chunks, [str(p)])
    assert len(blocks) == 2
    assert blocks[0]["type"] == "image"
    assert blocks[1]["type"] == "text"


# ---------------------------------------------------------------------------
# TC-015 — both inputs empty
# ---------------------------------------------------------------------------


def test_assemble_context_empty_inputs():
    """TC-015: Both lists empty → returns empty list."""
    provider = _make_provider()
    assert provider.assemble_context([], []) == []


# ---------------------------------------------------------------------------
# TC-016 — zero images → all text
# ---------------------------------------------------------------------------


def test_assemble_context_zero_images_text_only():
    """TC-016: No image paths → all output blocks are type 'text'."""
    provider = _make_provider()
    chunks = [_chunk(f"c{i}") for i in range(3)]
    blocks = provider.assemble_context(chunks, [])
    assert all(b["type"] == "text" for b in blocks)
    assert len(blocks) == 3


# ---------------------------------------------------------------------------
# TC-017 — config claude_model default
# ---------------------------------------------------------------------------


def test_config_claude_model_default():
    """TC-017: Settings.claude_model defaults to claude-haiku-4-5-20251001."""
    from config import Settings

    s = Settings(
        anthropic_api_key="sk-ant-real",
        database_url="postgresql://user:pass@localhost/db",
    )
    assert s.claude_model == "claude-haiku-4-5-20251001"
