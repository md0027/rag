"""
test_chat_endpoint.py — Unit tests for POST /chat (US_034)

Covers all ACs and edge cases for the RAG chat SSE endpoint.

TC-034-001  message > 4096 chars → HTTP 422
TC-034-002  missing message → HTTP 422
TC-034-003  invalid modality → HTTP 422
TC-034-004  provider not in Literal enum → HTTP 422
TC-034-005  unknown provider not in registry → HTTP 400
TC-034-006  SSE delivers tokens + [DONE] sentinel
TC-034-007  sources event emitted after [DONE] (text result)
TC-034-008  sources event has empty array when no retrieval results
TC-034-009  sources event includes image type when image result returned
TC-034-010  retrieval exception → HTTP 500
TC-034-011  embedding exception → HTTP 500
TC-034-012  provider timeout → error SSE event
TC-034-013  non-SSE fallback returns JSON with answer + sources
TC-034-014  session_id field is optional (no 422 when omitted)
TC-034-015  empty folders field triggers folder discovery
"""

import asyncio
import json
import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

_VALID_PAYLOAD = {
    "message": "What is atelectasis?",
    "folders": ["radiology"],
    "modality": "text",
    "provider": "claude",
}

_TEXT_SOURCE = {
    "result_type": "text",
    "chunk_text": "Atelectasis is a collapse of lung tissue.",
    "source_file": "chest_xray_report.pdf",
    "page_num": 3,
    "folder_name": "radiology",
    "file_hash": "abc123",
    "rrf_score": 0.85,
}

_IMAGE_SOURCE = {
    "result_type": "image",
    "source_file": "/data/radiology/img001.png",
    "page_num": 1,
    "folder_name": "radiology",
    "score": 0.12,
}


@pytest_asyncio.fixture
async def client(monkeypatch):
    """AsyncClient wired to the FastAPI app with required env vars set."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("DATABASE_URL", "postgresql://test:test@localhost/test")
    from main import app

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as ac:
        yield ac


def _sse_headers():
    return {"Accept": "text/event-stream"}


async def _async_gen(*items):
    """Yield a fixed sequence of items as an async generator."""
    for item in items:
        yield item


# ---------------------------------------------------------------------------
# TC-034-001: message > 4096 chars → HTTP 422
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_message_too_long_returns_422(client):
    """TC-034-001: message exceeding 4096 chars is rejected before routing."""
    payload = {**_VALID_PAYLOAD, "message": "x" * 4097}
    response = await client.post("/chat", json=payload, headers=_sse_headers())
    assert response.status_code == 422
    body = response.json()
    assert any("message" in str(e.get("loc", "")) for e in body["detail"])


# ---------------------------------------------------------------------------
# TC-034-002: missing message → HTTP 422
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_missing_message_returns_422(client):
    """TC-034-002: omitting the required message field returns HTTP 422."""
    payload = {"folders": ["radiology"], "modality": "text", "provider": "claude"}
    response = await client.post("/chat", json=payload, headers=_sse_headers())
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# TC-034-003: invalid modality → HTTP 422
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_invalid_modality_returns_422(client):
    """TC-034-003: modality outside Literal["text","images","both"] → HTTP 422."""
    payload = {**_VALID_PAYLOAD, "modality": "video"}
    response = await client.post("/chat", json=payload, headers=_sse_headers())
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# TC-034-004: provider not in Literal enum → HTTP 422
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_invalid_provider_literal_returns_422(client):
    """TC-034-004: provider value outside Literal enum → HTTP 422 (schema rejection)."""
    payload = {**_VALID_PAYLOAD, "provider": "gpt-4"}
    response = await client.post("/chat", json=payload, headers=_sse_headers())
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# TC-034-005: unknown provider not in registry → HTTP 400
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_unknown_provider_in_registry_returns_400(client, monkeypatch):
    """TC-034-005: provider passes Literal but registry raises ValueError → HTTP 400."""
    # Temporarily register "ollama" as a broken provider that raises ValueError
    import provider_registry as reg_module

    original_get = reg_module.registry.get_provider

    def _raise(name):
        raise ValueError(f"not registered: {name}")

    monkeypatch.setattr(reg_module.registry, "get_provider", _raise)

    payload = {**_VALID_PAYLOAD, "provider": "claude"}
    response = await client.post("/chat", json=payload, headers=_sse_headers())
    assert response.status_code == 400
    assert "Unknown provider" in response.json()["detail"]


# ---------------------------------------------------------------------------
# TC-034-006: SSE delivers tokens + [DONE] sentinel
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_sse_delivers_tokens_and_done(client, monkeypatch):
    """TC-034-006: valid request returns SSE stream with tokens followed by [DONE]."""
    mock_provider = MagicMock()
    mock_provider.supports_vision.return_value = False
    mock_provider.stream = MagicMock(
        return_value=_async_gen(
            "data: Hello\n\n",
            "data:  world\n\n",
            "data: [DONE]\n\n",
        )
    )

    with (
        patch("routers.chat.registry") as mock_registry,
        patch("routers.chat.embedder") as mock_embedder,
        patch("routers.chat.fusion") as mock_fusion,
        patch("routers.chat._get_all_folder_names", return_value=[]),
    ):
        import numpy as np

        mock_registry.get_provider.return_value = mock_provider
        mock_embedder.embed_texts.return_value = np.zeros((1, 384), dtype="float32")
        mock_embedder.embed_text_for_image_search.return_value = np.zeros(512, dtype="float32")
        mock_fusion.search.return_value = []

        response = await client.post("/chat", json=_VALID_PAYLOAD, headers=_sse_headers())

    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
    body = response.text
    assert "data: Hello\n\n" in body
    assert "data: [DONE]\n\n" in body


# ---------------------------------------------------------------------------
# TC-034-007: sources event emitted after [DONE]
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_sources_event_after_done(client, monkeypatch):
    """TC-034-007: text source in retrieval results → sources event after [DONE]."""
    mock_provider = MagicMock()
    mock_provider.supports_vision.return_value = False
    mock_provider.stream = MagicMock(
        return_value=_async_gen("data: answer\n\n", "data: [DONE]\n\n")
    )

    with (
        patch("routers.chat.registry") as mock_registry,
        patch("routers.chat.embedder") as mock_embedder,
        patch("routers.chat.fusion") as mock_fusion,
    ):
        import numpy as np

        mock_registry.get_provider.return_value = mock_provider
        mock_embedder.embed_texts.return_value = np.zeros((1, 384), dtype="float32")
        mock_embedder.embed_text_for_image_search.return_value = np.zeros(512, dtype="float32")
        mock_fusion.search.return_value = [_TEXT_SOURCE]

        response = await client.post("/chat", json=_VALID_PAYLOAD, headers=_sse_headers())

    body = response.text
    done_pos = body.find("data: [DONE]\n\n")
    sources_pos = body.find('"event": "sources"') or body.find('"event":"sources"')

    # [DONE] must appear before sources event
    assert done_pos != -1, "[DONE] sentinel not found in SSE stream"
    assert done_pos < sources_pos or (
        # JSON might be compact-serialized; search for 'sources' payload
        '"event"' in body[done_pos:]
    )

    # Verify sources payload content
    # Find the sources data line
    lines = [l for l in body.split("\n") if l.startswith("data: ") and '"event"' in l]
    assert lines, "No sources event line found"
    sources_data = json.loads(lines[-1][len("data: "):])
    assert sources_data["event"] == "sources"
    assert len(sources_data["data"]) == 1
    assert sources_data["data"][0]["type"] == "text"
    assert sources_data["data"][0]["folder"] == "radiology"
    assert sources_data["data"][0]["file"] == "chest_xray_report.pdf"
    assert sources_data["data"][0]["page"] == 3
    assert "Atelectasis" in sources_data["data"][0]["chunkText"]


# ---------------------------------------------------------------------------
# TC-034-008: empty sources array when no retrieval results
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_sources_empty_when_no_results(client, monkeypatch):
    """TC-034-008: zero retrieval results → sources event with empty data array."""
    mock_provider = MagicMock()
    mock_provider.supports_vision.return_value = False
    mock_provider.stream = MagicMock(
        return_value=_async_gen("data: [DONE]\n\n")
    )

    with (
        patch("routers.chat.registry") as mock_registry,
        patch("routers.chat.embedder") as mock_embedder,
        patch("routers.chat.fusion") as mock_fusion,
    ):
        import numpy as np

        mock_registry.get_provider.return_value = mock_provider
        mock_embedder.embed_texts.return_value = np.zeros((1, 384), dtype="float32")
        mock_embedder.embed_text_for_image_search.return_value = np.zeros(512, dtype="float32")
        mock_fusion.search.return_value = []

        response = await client.post("/chat", json=_VALID_PAYLOAD, headers=_sse_headers())

    lines = [l for l in response.text.split("\n") if l.startswith("data: ") and '"event"' in l]
    assert lines, "Sources event not emitted"
    sources_data = json.loads(lines[-1][len("data: "):])
    assert sources_data["data"] == []


# ---------------------------------------------------------------------------
# TC-034-009: image source in sources payload
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_sources_includes_image_type(client, monkeypatch):
    """TC-034-009: image retrieval result → sources payload has type=image with imageUrl."""
    mock_provider = MagicMock()
    mock_provider.supports_vision.return_value = True
    mock_provider.stream = MagicMock(
        return_value=_async_gen("data: [DONE]\n\n")
    )

    with (
        patch("routers.chat.registry") as mock_registry,
        patch("routers.chat.embedder") as mock_embedder,
        patch("routers.chat.fusion") as mock_fusion,
        patch("os.path.isfile", return_value=False),  # skip actual file read
    ):
        import numpy as np

        mock_registry.get_provider.return_value = mock_provider
        mock_embedder.embed_texts.return_value = np.zeros((1, 384), dtype="float32")
        mock_embedder.embed_text_for_image_search.return_value = np.zeros(512, dtype="float32")
        mock_fusion.search.return_value = [_IMAGE_SOURCE]

        payload = {**_VALID_PAYLOAD, "modality": "both"}
        response = await client.post("/chat", json=payload, headers=_sse_headers())

    lines = [l for l in response.text.split("\n") if l.startswith("data: ") and '"event"' in l]
    assert lines
    sources_data = json.loads(lines[-1][len("data: "):])
    img_sources = [s for s in sources_data["data"] if s["type"] == "image"]
    assert len(img_sources) == 1
    assert img_sources[0]["folder"] == "radiology"
    assert "imageUrl" in img_sources[0]
    assert img_sources[0]["imageUrl"].startswith("/images/")


# ---------------------------------------------------------------------------
# TC-034-010: retrieval exception → HTTP 500
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_retrieval_exception_returns_500(client, monkeypatch):
    """TC-034-010: fusion.search raises → HTTP 500 with sanitised message."""
    mock_provider = MagicMock()
    mock_provider.supports_vision.return_value = False

    with (
        patch("routers.chat.registry") as mock_registry,
        patch("routers.chat.embedder") as mock_embedder,
        patch("routers.chat.fusion") as mock_fusion,
    ):
        import numpy as np

        mock_registry.get_provider.return_value = mock_provider
        mock_embedder.embed_texts.return_value = np.zeros((1, 384), dtype="float32")
        mock_embedder.embed_text_for_image_search.return_value = np.zeros(512, dtype="float32")
        mock_fusion.search.side_effect = RuntimeError("DB connection timeout")

        response = await client.post("/chat", json=_VALID_PAYLOAD, headers=_sse_headers())

    assert response.status_code == 500
    assert "Retrieval" in response.json()["detail"] or "unavailable" in response.json()["detail"]


# ---------------------------------------------------------------------------
# TC-034-011: embedding exception → HTTP 500
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_embedding_exception_returns_500(client, monkeypatch):
    """TC-034-011: embed_texts raises → HTTP 500 before any retrieval."""
    mock_provider = MagicMock()
    mock_provider.supports_vision.return_value = False

    with (
        patch("routers.chat.registry") as mock_registry,
        patch("routers.chat.embedder") as mock_embedder,
        patch("routers.chat.fusion") as mock_fusion,
    ):
        mock_registry.get_provider.return_value = mock_provider
        mock_embedder.embed_texts.side_effect = OSError("Model weights unavailable")

        response = await client.post("/chat", json=_VALID_PAYLOAD, headers=_sse_headers())

    assert response.status_code == 500
    assert "Embedding" in response.json()["detail"] or "unavailable" in response.json()["detail"]
    mock_fusion.search.assert_not_called()


# ---------------------------------------------------------------------------
# TC-034-012: provider timeout → error SSE event
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_provider_timeout_emits_error_event(client, monkeypatch):
    """TC-034-012: first token delayed >10s → timeout error event + [DONE]."""

    async def _slow_gen():
        await asyncio.sleep(15)  # exceeds _FIRST_TOKEN_TIMEOUT_S
        yield "data: token\n\n"

    mock_provider = MagicMock()
    mock_provider.supports_vision.return_value = False
    mock_provider.stream = MagicMock(return_value=_slow_gen())

    with (
        patch("routers.chat.registry") as mock_registry,
        patch("routers.chat.embedder") as mock_embedder,
        patch("routers.chat.fusion") as mock_fusion,
        patch("routers.chat._FIRST_TOKEN_TIMEOUT_S", 0.01),  # short timeout for test speed
    ):
        import numpy as np

        mock_registry.get_provider.return_value = mock_provider
        mock_embedder.embed_texts.return_value = np.zeros((1, 384), dtype="float32")
        mock_embedder.embed_text_for_image_search.return_value = np.zeros(512, dtype="float32")
        mock_fusion.search.return_value = []

        response = await client.post("/chat", json=_VALID_PAYLOAD, headers=_sse_headers())

    body = response.text
    assert "Provider timeout" in body
    assert "data: [DONE]\n\n" in body


# ---------------------------------------------------------------------------
# TC-034-013: non-SSE fallback returns JSON
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_non_sse_returns_json(client, monkeypatch):
    """TC-034-013: request without Accept: text/event-stream → JSON response."""
    mock_provider = MagicMock()
    mock_provider.supports_vision.return_value = False
    mock_provider.generate = MagicMock(return_value="Atelectasis is a lung collapse.")

    with (
        patch("routers.chat.registry") as mock_registry,
        patch("routers.chat.embedder") as mock_embedder,
        patch("routers.chat.fusion") as mock_fusion,
    ):
        import numpy as np

        mock_registry.get_provider.return_value = mock_provider
        mock_embedder.embed_texts.return_value = np.zeros((1, 384), dtype="float32")
        mock_embedder.embed_text_for_image_search.return_value = np.zeros(512, dtype="float32")
        mock_fusion.search.return_value = [_TEXT_SOURCE]

        response = await client.post("/chat", json=_VALID_PAYLOAD)  # no SSE header

    assert response.status_code == 200
    body = response.json()
    assert "answer" in body
    assert "sources" in body
    assert body["answer"] == "Atelectasis is a lung collapse."
    assert len(body["sources"]) == 1


# ---------------------------------------------------------------------------
# TC-034-014: session_id is optional — no 422 when omitted
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_session_id_optional(client, monkeypatch):
    """TC-034-014: ChatRequest without session_id is valid (field is optional)."""
    mock_provider = MagicMock()
    mock_provider.supports_vision.return_value = False
    mock_provider.stream = MagicMock(
        return_value=_async_gen("data: [DONE]\n\n")
    )

    with (
        patch("routers.chat.registry") as mock_registry,
        patch("routers.chat.embedder") as mock_embedder,
        patch("routers.chat.fusion") as mock_fusion,
    ):
        import numpy as np

        mock_registry.get_provider.return_value = mock_provider
        mock_embedder.embed_texts.return_value = np.zeros((1, 384), dtype="float32")
        mock_embedder.embed_text_for_image_search.return_value = np.zeros(512, dtype="float32")
        mock_fusion.search.return_value = []

        # No session_id in payload
        payload = {"message": "test query", "folders": ["radiology"]}
        response = await client.post("/chat", json=payload, headers=_sse_headers())

    assert response.status_code == 200


# ---------------------------------------------------------------------------
# TC-034-015: empty folders triggers folder discovery
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_empty_folders_triggers_discovery(client, monkeypatch):
    """TC-034-015: empty folders [] causes _get_all_folder_names() to be called."""
    mock_provider = MagicMock()
    mock_provider.supports_vision.return_value = False
    mock_provider.stream = MagicMock(
        return_value=_async_gen("data: [DONE]\n\n")
    )

    discovered_folders = ["radiology", "pathology"]

    with (
        patch("routers.chat.registry") as mock_registry,
        patch("routers.chat.embedder") as mock_embedder,
        patch("routers.chat.fusion") as mock_fusion,
        patch("routers.chat._get_all_folder_names", return_value=discovered_folders) as mock_discover,
    ):
        import numpy as np

        mock_registry.get_provider.return_value = mock_provider
        mock_embedder.embed_texts.return_value = np.zeros((1, 384), dtype="float32")
        mock_embedder.embed_text_for_image_search.return_value = np.zeros(512, dtype="float32")
        mock_fusion.search.return_value = []

        payload = {**_VALID_PAYLOAD, "folders": []}
        response = await client.post("/chat", json=payload, headers=_sse_headers())

    assert response.status_code == 200
    mock_discover.assert_called_once()
    # fusion.search called with discovered folder names
    call_kwargs = mock_fusion.search.call_args
    assert call_kwargs is not None
    passed_folders = call_kwargs.kwargs.get("folder_names") or call_kwargs.args[2]
    assert set(passed_folders) == set(discovered_folders)
