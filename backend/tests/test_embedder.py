"""
test_embedder.py — Unit tests for backend/embedder.py.

All heavy ML dependencies (torch, sentence_transformers, open_clip, PIL) are
intercepted via sys.modules pre-population so that tests run fully offline
without downloading any model weights or requiring a GPU.

Coverage:
  TC-001  embed_texts([]) → shape (0, 384), no model loaded (AC-4)
  TC-002  embed_images([]) → shape (0, 512), no model loaded (AC-4)
  TC-003  embed_texts single item → shape (1, 384) (AC-1)
  TC-004  embed_texts batch → shape (3, 384) (AC-1)
  TC-005  embed_texts dtype == float32 (AC-1)
  TC-006  embed_texts vectors are L2-normalised (AC-5)
  TC-007  embed_images single path → shape (1, 512) (AC-2)
  TC-008  embed_images two paths → shape (2, 512) (AC-2)
  TC-009  embed_images dtype == float32 (AC-2)
  TC-010  embed_images vectors are L2-normalised (AC-5)
  TC-011  Corrupted image → WARNING logged, partial output (edge)
  TC-012  All images corrupt → shape (0, 512), no raise (edge)
  TC-013  Text model singleton — constructor called once for two embed calls (AC-6)
  TC-014  Image model singleton — loader called once for two embed calls (AC-6)
"""

import contextlib
import logging
import os
import sys
import types

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# ---------------------------------------------------------------------------
# _MockTensor — numpy-backed torch tensor replacement
# ---------------------------------------------------------------------------


class _MockTensor:
    """Supports the tensor operations used inside embedder.embed_images."""

    def __init__(self, data):
        self._data = np.asarray(data, dtype=np.float32)

    # Simulates next(model.parameters()).device
    @property
    def device(self):
        return "cpu"

    def to(self, device):
        return self

    def norm(self, dim=-1, keepdim=True):
        norms = np.linalg.norm(self._data, axis=dim, keepdims=keepdim)
        return _MockTensor(norms)

    def __truediv__(self, other):
        if isinstance(other, _MockTensor):
            return _MockTensor(self._data / other._data)
        return _MockTensor(self._data / other)

    def cpu(self):
        return self

    def numpy(self):
        return self._data

    def astype(self, dtype):
        # Supports features.cpu().numpy().astype(np.float32)
        return self._data.astype(dtype)

    @property
    def shape(self):
        return self._data.shape


# ---------------------------------------------------------------------------
# Mock: torch
# ---------------------------------------------------------------------------

_mock_torch = types.ModuleType("torch")
_mock_torch.cuda = types.SimpleNamespace(
    is_available=lambda: False,
    OutOfMemoryError=type("OutOfMemoryError", (RuntimeError,), {}),
)


@contextlib.contextmanager
def _no_grad_ctx():
    yield


_mock_torch.no_grad = _no_grad_ctx


def _torch_stack(tensors, dim=0):
    arrays = [t._data if isinstance(t, _MockTensor) else np.array(t) for t in tensors]
    return _MockTensor(np.stack(arrays, axis=dim))


_mock_torch.stack = _torch_stack
sys.modules["torch"] = _mock_torch

# ---------------------------------------------------------------------------
# Mock: PIL / PIL.Image
# ---------------------------------------------------------------------------

_mock_pil = types.ModuleType("PIL")
_mock_pil_image = types.ModuleType("PIL.Image")


class _MockPILImage:
    def convert(self, mode):
        return self


def _default_pil_open(path):
    return _MockPILImage()


_mock_pil_image.open = _default_pil_open
_mock_pil.Image = _mock_pil_image
sys.modules["PIL"] = _mock_pil
sys.modules["PIL.Image"] = _mock_pil_image

# ---------------------------------------------------------------------------
# Mock: sentence_transformers
# ---------------------------------------------------------------------------

_mock_st_module = types.ModuleType("sentence_transformers")
_st_constructor_calls = [0]


class _MockSentenceTransformer:
    def __init__(self, name, device="cpu"):
        _st_constructor_calls[0] += 1
        self.name = name
        self.device = device

    def encode(
        self,
        texts,
        batch_size=32,
        normalize_embeddings=False,
        convert_to_numpy=True,
        show_progress_bar=False,
    ):
        n = len(texts)
        data = np.ones((n, 384), dtype=np.float32)
        if normalize_embeddings:
            norms = np.linalg.norm(data, axis=1, keepdims=True)
            data = data / norms
        return data


_mock_st_module.SentenceTransformer = _MockSentenceTransformer
sys.modules["sentence_transformers"] = _mock_st_module

# ---------------------------------------------------------------------------
# Mock: open_clip
# ---------------------------------------------------------------------------

_mock_open_clip_module = types.ModuleType("open_clip")
_clip_loader_calls = [0]


class _MockCLIPModel:
    def eval(self):
        return self

    def parameters(self):
        # Yield a _MockTensor so next(model.parameters()).device returns "cpu"
        yield _MockTensor(np.zeros(1))

    def encode_image(self, batch):
        n = batch.shape[0]
        return _MockTensor(np.ones((n, 512), dtype=np.float32))


def _mock_preprocess(img):
    # Returns a (3, 224, 224) dummy tensor for each image
    return _MockTensor(np.zeros((3, 224, 224), dtype=np.float32))


def _mock_create_model_from_pretrained(name, device="cpu"):
    _clip_loader_calls[0] += 1
    return _MockCLIPModel(), _mock_preprocess


_mock_open_clip_module.create_model_from_pretrained = _mock_create_model_from_pretrained
sys.modules["open_clip"] = _mock_open_clip_module

# ---------------------------------------------------------------------------
# Import embedder AFTER mocks are in place
# ---------------------------------------------------------------------------

import embedder  # noqa: E402

import pytest  # noqa: E402


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def reset_state():
    """Reset module singletons and call counters before every test."""
    embedder._text_model = None
    embedder._image_model = None
    embedder._image_preprocess = None
    _st_constructor_calls[0] = 0
    _clip_loader_calls[0] = 0
    _mock_pil_image.open = _default_pil_open
    yield
    embedder._text_model = None
    embedder._image_model = None
    embedder._image_preprocess = None


# ---------------------------------------------------------------------------
# TC-001, TC-002 — Empty-input guard (AC-4)
# ---------------------------------------------------------------------------


class TestEmptyGuard:
    def test_tc001_embed_texts_empty_returns_zero_shape(self):
        """TC-001: embed_texts([]) → shape (0, 384), dtype float32, no model loaded."""
        result = embedder.embed_texts([])
        assert result.shape == (0, 384)
        assert result.dtype == np.float32
        assert _st_constructor_calls[0] == 0, "Model must not be loaded for empty input"

    def test_tc002_embed_images_empty_returns_zero_shape(self):
        """TC-002: embed_images([]) → shape (0, 512), dtype float32, no model loaded."""
        result = embedder.embed_images([])
        assert result.shape == (0, 512)
        assert result.dtype == np.float32
        assert _clip_loader_calls[0] == 0, "Model must not be loaded for empty input"


# ---------------------------------------------------------------------------
# TC-003 – TC-006 — Text embedding (AC-1, AC-5)
# ---------------------------------------------------------------------------


class TestTextEmbedding:
    def test_tc003_embed_texts_single_shape(self):
        """TC-003: Single text input → shape (1, 384)."""
        result = embedder.embed_texts(["radiology report findings normal"])
        assert result.shape == (1, 384)

    def test_tc004_embed_texts_batch_shape(self):
        """TC-004: Three text inputs → shape (3, 384)."""
        result = embedder.embed_texts(["text one", "text two", "text three"])
        assert result.shape == (3, 384)

    def test_tc005_embed_texts_dtype_float32(self):
        """TC-005: Output dtype is float32."""
        result = embedder.embed_texts(["sample chunk"])
        assert result.dtype == np.float32

    def test_tc006_embed_texts_vectors_l2_normalised(self):
        """TC-006: Each output vector has unit L2 norm (AC-5)."""
        result = embedder.embed_texts(["chunk one", "chunk two"])
        norms = np.linalg.norm(result, axis=1)
        np.testing.assert_allclose(norms, np.ones(len(norms)), atol=1e-5)


# ---------------------------------------------------------------------------
# TC-007 – TC-010 — Image embedding (AC-2, AC-5)
# ---------------------------------------------------------------------------


class TestImageEmbedding:
    def test_tc007_embed_images_single_shape(self):
        """TC-007: Single path → shape (1, 512)."""
        result = embedder.embed_images(["image_001.png"])
        assert result.shape == (1, 512)

    def test_tc008_embed_images_batch_shape(self):
        """TC-008: Two paths → shape (2, 512)."""
        result = embedder.embed_images(["a.png", "b.png"])
        assert result.shape == (2, 512)

    def test_tc009_embed_images_dtype_float32(self):
        """TC-009: Output dtype is float32."""
        result = embedder.embed_images(["scan.png"])
        assert result.dtype == np.float32

    def test_tc010_embed_images_vectors_l2_normalised(self):
        """TC-010: Each output image vector has unit L2 norm (AC-5)."""
        result = embedder.embed_images(["img_a.png", "img_b.png"])
        norms = np.linalg.norm(result, axis=1)
        np.testing.assert_allclose(norms, np.ones(len(norms)), atol=1e-5)


# ---------------------------------------------------------------------------
# TC-011, TC-012 — Corrupted image edge cases
# ---------------------------------------------------------------------------


class TestCorruptedImage:
    def test_tc011_corrupted_image_warning_logged(self, caplog):
        """TC-011: Corrupted image path → WARNING logged, valid images still embedded."""
        corrupt_path = "corrupt.png"
        valid_path = "valid.png"

        def patched_open(path):
            if path == corrupt_path:
                raise OSError("zero-byte file")
            return _MockPILImage()

        _mock_pil_image.open = patched_open

        with caplog.at_level(logging.WARNING, logger="embedder"):
            result = embedder.embed_images([corrupt_path, valid_path])

        assert result.shape == (1, 512)
        assert any(
            "Skipping" in r.getMessage() for r in caplog.records
            if r.levelno == logging.WARNING
        )

    def test_tc012_all_images_corrupt_returns_zero_shape(self):
        """TC-012: When all images fail to load, returns (0, 512) without raising."""
        def always_raise(path):
            raise OSError("corrupt")

        _mock_pil_image.open = always_raise

        result = embedder.embed_images(["bad1.png", "bad2.png"])
        assert result.shape == (0, 512)
        assert result.dtype == np.float32


# ---------------------------------------------------------------------------
# TC-013, TC-014 — Singleton / lazy-load (AC-6)
# ---------------------------------------------------------------------------


class TestSingleton:
    def test_tc013_text_model_loaded_only_once(self):
        """TC-013: Calling embed_texts twice only constructs the model once (AC-6)."""
        embedder.embed_texts(["first call"])
        embedder.embed_texts(["second call"])
        assert _st_constructor_calls[0] == 1, (
            f"Expected 1 SentenceTransformer construction, got {_st_constructor_calls[0]}"
        )

    def test_tc014_image_model_loaded_only_once(self):
        """TC-014: Calling embed_images twice only calls create_model_from_pretrained once (AC-6)."""
        embedder.embed_images(["img1.png"])
        embedder.embed_images(["img2.png"])
        assert _clip_loader_calls[0] == 1, (
            f"Expected 1 create_model_from_pretrained call, got {_clip_loader_calls[0]}"
        )
