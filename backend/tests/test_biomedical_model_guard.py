"""
test_biomedical_model_guard.py — Unit tests for US_039 Biomedical Model Guard.

Covers:
  TC-001  _validate_text_model accepts valid biomedical model name
  TC-002  _validate_text_model rejects generic model name (ValueError + message)
  TC-003  _validate_text_model rejects empty string
  TC-004  _validate_text_model strips whitespace — valid padded name accepted
  TC-005  _validate_text_model strips whitespace — padded generic still rejected
  TC-006  _validate_image_model accepts BiomedCLIP name
  TC-007  _validate_image_model rejects generic CLIP name (ValueError + message)
  TC-008  _ALLOWED_TEXT_MODELS is a frozenset (immutable at runtime)
  TC-009  _ALLOWED_IMAGE_MODELS is a frozenset (immutable at runtime)
  TC-010  embed_texts uses env var TEXT_EMBEDDING_MODEL when set to valid name
  TC-011  embed_texts raises ValueError for invalid TEXT_EMBEDDING_MODEL env var
  TC-012  embed_images raises ValueError for invalid IMAGE_EMBEDDING_MODEL env var
  TC-013  _detect_section matches "IMPRESSION:" (with colon)
  TC-014  _detect_section matches section header mid-paragraph
  TC-015  _detect_section returns None for header word without colon
  TC-016  chunk_text preserves "IMPRESSION:" verbatim in output chunk text
  TC-017  chunk_text preserves medical abbreviations character-for-character
  TC-018  chunk_text preserves non-ASCII Greek letters unchanged
  EC-001  _detect_section matches "FINDINGS :" (space before colon per \\s*: regex)
"""

import contextlib
import os
import sys
import types

import numpy as np
import pytest

# ---------------------------------------------------------------------------
# Minimal ML mocks (mirrors test_embedder.py approach)
# These must be injected before importing embedder.
# ---------------------------------------------------------------------------

_st_constructor_calls = [0]
_clip_loader_calls = [0]


class _MockSentenceTransformer:
    def __init__(self, name, device="cpu"):
        _st_constructor_calls[0] += 1

    def encode(self, texts, **kwargs):
        n = len(texts)
        data = np.ones((n, 384), dtype=np.float32)
        if kwargs.get("normalize_embeddings"):
            norms = np.linalg.norm(data, axis=1, keepdims=True)
            data = data / norms
        return data


_mock_st_module = types.ModuleType("sentence_transformers")
_mock_st_module.SentenceTransformer = _MockSentenceTransformer
sys.modules.setdefault("sentence_transformers", _mock_st_module)


class _MockTensor:
    def __init__(self, data):
        self._data = np.asarray(data, dtype=np.float32)

    @property
    def device(self):
        return "cpu"

    def to(self, device):
        return self

    def norm(self, dim=-1, keepdim=True):
        return _MockTensor(np.linalg.norm(self._data, axis=dim, keepdims=keepdim))

    def __truediv__(self, other):
        if isinstance(other, _MockTensor):
            return _MockTensor(self._data / other._data)
        return _MockTensor(self._data / other)

    def cpu(self):
        return self

    def numpy(self):
        return self._data

    def astype(self, dtype):
        return self._data.astype(dtype)

    @property
    def shape(self):
        return self._data.shape


class _MockCLIPModel:
    def eval(self):
        return self

    def parameters(self):
        yield _MockTensor(np.zeros(1))

    def encode_image(self, batch):
        return _MockTensor(np.ones((batch.shape[0], 512), dtype=np.float32))


def _mock_stack(tensors, dim=0):
    arrays = [t._data if isinstance(t, _MockTensor) else np.array(t) for t in tensors]
    return _MockTensor(np.stack(arrays, axis=dim))


_mock_torch = types.ModuleType("torch")
_mock_torch.cuda = types.SimpleNamespace(
    is_available=lambda: False,
    OutOfMemoryError=type("OutOfMemoryError", (RuntimeError,), {}),
)


@contextlib.contextmanager
def _no_grad_ctx():
    yield


_mock_torch.no_grad = _no_grad_ctx
_mock_torch.stack = _mock_stack
sys.modules.setdefault("torch", _mock_torch)


def _mock_create_model(name, device="cpu"):
    _clip_loader_calls[0] += 1
    return _MockCLIPModel(), lambda img: _MockTensor(np.zeros((3, 224, 224)))


_mock_open_clip = types.ModuleType("open_clip")
_mock_open_clip.create_model_from_pretrained = _mock_create_model
sys.modules.setdefault("open_clip", _mock_open_clip)

_mock_pil = types.ModuleType("PIL")
_mock_pil_image = types.ModuleType("PIL.Image")


class _MockPILImage:
    def convert(self, mode):
        return self


_mock_pil_image.open = lambda path: _MockPILImage()
_mock_pil.Image = _mock_pil_image
sys.modules.setdefault("PIL", _mock_pil)
sys.modules.setdefault("PIL.Image", _mock_pil_image)

# ---------------------------------------------------------------------------
# Import units under test AFTER mocks are registered
# ---------------------------------------------------------------------------

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import embedder  # noqa: E402
from embedder import (  # noqa: E402
    _ALLOWED_IMAGE_MODELS,
    _ALLOWED_TEXT_MODELS,
    _validate_image_model,
    _validate_text_model,
)
from chunker import _detect_section, chunk_text  # noqa: E402

# Known valid names (mirrors the frozenset constants)
_VALID_TEXT_MODEL = "pritamdeka/S-PubMedBert-MS-MARCO"
_VALID_IMAGE_MODEL = "hf-hub:microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def reset_embedder_state():
    """Reset module singletons and call counters before every test."""
    embedder._text_model = None
    embedder._image_model = None
    embedder._image_preprocess = None
    _st_constructor_calls[0] = 0
    _clip_loader_calls[0] = 0
    yield
    embedder._text_model = None
    embedder._image_model = None
    embedder._image_preprocess = None


# ---------------------------------------------------------------------------
# TC-001 — _validate_text_model accepts valid biomedical name
# ---------------------------------------------------------------------------

def test_validate_text_model_accepts_valid():
    """TC-001: Valid biomedical text model name is accepted and returned."""
    result = _validate_text_model(_VALID_TEXT_MODEL)
    assert result == _VALID_TEXT_MODEL


# ---------------------------------------------------------------------------
# TC-002 — _validate_text_model rejects generic model name
# ---------------------------------------------------------------------------

def test_validate_text_model_rejects_generic():
    """TC-002: Generic model name raises ValueError with correct message."""
    with pytest.raises(ValueError) as exc_info:
        _validate_text_model("all-MiniLM-L6-v2")
    msg = str(exc_info.value)
    assert "Invalid text embedding model 'all-MiniLM-L6-v2'" in msg
    assert "biomedical-tuned" in msg


# ---------------------------------------------------------------------------
# TC-003 — _validate_text_model rejects empty string
# ---------------------------------------------------------------------------

def test_validate_text_model_rejects_empty():
    """TC-003: Empty string raises ValueError."""
    with pytest.raises(ValueError) as exc_info:
        _validate_text_model("")
    assert "Invalid text embedding model ''" in str(exc_info.value)


# ---------------------------------------------------------------------------
# TC-004 — _validate_text_model strips whitespace and accepts valid
# ---------------------------------------------------------------------------

def test_validate_text_model_strips_whitespace_valid():
    """TC-004: Whitespace-padded valid name is stripped and accepted."""
    result = _validate_text_model(f"  {_VALID_TEXT_MODEL}  ")
    assert result == _VALID_TEXT_MODEL


# ---------------------------------------------------------------------------
# TC-005 — _validate_text_model strips whitespace then rejects generic
# ---------------------------------------------------------------------------

def test_validate_text_model_strips_whitespace_generic_rejected():
    """TC-005: Whitespace-padded generic name is stripped then rejected."""
    with pytest.raises(ValueError) as exc_info:
        _validate_text_model(" all-MiniLM-L6-v2 ")
    # Stripped name should appear in the message (not with spaces)
    assert "'all-MiniLM-L6-v2'" in str(exc_info.value)


# ---------------------------------------------------------------------------
# TC-006 — _validate_image_model accepts BiomedCLIP name
# ---------------------------------------------------------------------------

def test_validate_image_model_accepts_valid():
    """TC-006: Valid BiomedCLIP image model name is accepted and returned."""
    result = _validate_image_model(_VALID_IMAGE_MODEL)
    assert result == _VALID_IMAGE_MODEL


# ---------------------------------------------------------------------------
# TC-007 — _validate_image_model rejects generic CLIP model
# ---------------------------------------------------------------------------

def test_validate_image_model_rejects_generic_clip():
    """TC-007: Generic CLIP model raises ValueError with correct message."""
    with pytest.raises(ValueError) as exc_info:
        _validate_image_model("openai/clip-vit-base-patch32")
    assert "Only BiomedCLIP is permitted" in str(exc_info.value)


# ---------------------------------------------------------------------------
# TC-008 — _ALLOWED_TEXT_MODELS is a frozenset
# ---------------------------------------------------------------------------

def test_allowed_text_models_is_frozenset():
    """TC-008: _ALLOWED_TEXT_MODELS is a frozenset — immutable at runtime (AC-6)."""
    assert isinstance(_ALLOWED_TEXT_MODELS, frozenset)
    # Confirm it cannot be extended via .add() at runtime
    with pytest.raises(AttributeError):
        _ALLOWED_TEXT_MODELS.add("new-model")


# ---------------------------------------------------------------------------
# TC-009 — _ALLOWED_IMAGE_MODELS is a frozenset
# ---------------------------------------------------------------------------

def test_allowed_image_models_is_frozenset():
    """TC-009: _ALLOWED_IMAGE_MODELS is a frozenset — immutable at runtime (AC-6)."""
    assert isinstance(_ALLOWED_IMAGE_MODELS, frozenset)
    with pytest.raises(AttributeError):
        _ALLOWED_IMAGE_MODELS.add("new-image-model")


# ---------------------------------------------------------------------------
# TC-010 — embed_texts uses TEXT_EMBEDDING_MODEL env var when valid
# ---------------------------------------------------------------------------

def test_embed_texts_uses_valid_env_var_model(monkeypatch):
    """TC-010: embed_texts uses TEXT_EMBEDDING_MODEL env var when set to a valid name."""
    monkeypatch.setenv("TEXT_EMBEDDING_MODEL", _VALID_TEXT_MODEL)
    result = embedder.embed_texts(["radiology report text"])
    assert result.shape == (1, 384)
    assert _st_constructor_calls[0] == 1


# ---------------------------------------------------------------------------
# TC-011 — embed_texts raises ValueError for invalid TEXT_EMBEDDING_MODEL
# ---------------------------------------------------------------------------

def test_embed_texts_raises_for_invalid_text_env_var(monkeypatch):
    """TC-011: ValueError raised when TEXT_EMBEDDING_MODEL is a generic model (AC-3)."""
    monkeypatch.setenv("TEXT_EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    with pytest.raises(ValueError) as exc_info:
        embedder.embed_texts(["some text"])
    assert "Invalid text embedding model" in str(exc_info.value)
    # Model constructor must NOT be called — application should not proceed to load
    assert _st_constructor_calls[0] == 0


# ---------------------------------------------------------------------------
# TC-012 — embed_images raises ValueError for invalid IMAGE_EMBEDDING_MODEL
# ---------------------------------------------------------------------------

def test_embed_images_raises_for_invalid_image_env_var(monkeypatch):
    """TC-012: ValueError raised when IMAGE_EMBEDDING_MODEL is a generic CLIP model (AC-2)."""
    monkeypatch.setenv("IMAGE_EMBEDDING_MODEL", "openai/clip-vit-base-patch32")
    with pytest.raises(ValueError) as exc_info:
        embedder.embed_images(["image.png"])
    assert "Invalid image embedding model" in str(exc_info.value)
    # Model loader must NOT be called
    assert _clip_loader_calls[0] == 0


# ---------------------------------------------------------------------------
# TC-013 — _detect_section matches "IMPRESSION:" (with colon)
# ---------------------------------------------------------------------------

def test_detect_section_matches_impression_with_colon():
    """TC-013: 'IMPRESSION:' is detected as a section header (AC-4)."""
    result = _detect_section("IMPRESSION: The lung fields are clear.")
    assert result == "IMPRESSION"


# ---------------------------------------------------------------------------
# TC-014 — _detect_section matches header mid-paragraph
# ---------------------------------------------------------------------------

def test_detect_section_matches_mid_paragraph():
    """TC-014: Section header mid-paragraph (no newline) is still detected (AC-4 edge case)."""
    result = _detect_section("See below. FINDINGS: consolidation in right lower lobe.")
    assert result == "FINDINGS"


# ---------------------------------------------------------------------------
# TC-015 — _detect_section returns None for header word without colon
# ---------------------------------------------------------------------------

def test_detect_section_no_match_without_colon():
    """TC-015: Header word used as common noun (no colon) returns None (precision improvement)."""
    result = _detect_section("The overall impression was positive and unremarkable.")
    assert result is None


# ---------------------------------------------------------------------------
# TC-016 — chunk_text preserves "IMPRESSION:" verbatim in output
# ---------------------------------------------------------------------------

def test_chunk_text_preserves_impression_verbatim():
    """TC-016: 'IMPRESSION:' header appears character-for-character identical in output (AC-4)."""
    text = "IMPRESSION: The cardiac silhouette is normal. " + " ".join(["word"] * 60)
    chunks = chunk_text(text)
    all_text = " ".join(c.text for c in chunks)
    assert "IMPRESSION:" in all_text


# ---------------------------------------------------------------------------
# TC-017 — chunk_text preserves medical abbreviations unchanged
# ---------------------------------------------------------------------------

def test_chunk_text_preserves_medical_terminology():
    """TC-017: Medical terms are preserved character-for-character (AC-5)."""
    terms = ["CT angiography", "T2-weighted MRI", "SUV 3.2", "FDG-PET/CT", "GFR <60 mL/min/1.73m²"]
    # Build text that is short enough to be a single chunk
    text = "TECHNIQUE: " + " ".join(terms) + " normal study."
    chunks = chunk_text(text)
    assert len(chunks) > 0
    all_text = " ".join(c.text for c in chunks)
    for term in terms:
        assert term in all_text, f"Medical term '{term}' was not preserved verbatim"


# ---------------------------------------------------------------------------
# TC-018 — chunk_text preserves non-ASCII Greek letters
# ---------------------------------------------------------------------------

def test_chunk_text_preserves_greek_letters():
    """TC-018: Non-ASCII Greek letters (α, β) pass through unchanged (AC-5 edge case)."""
    text = "FINDINGS: α-fetoprotein elevated. β-hCG within normal limits."
    chunks = chunk_text(text)
    assert len(chunks) > 0
    all_text = " ".join(c.text for c in chunks)
    assert "α-fetoprotein" in all_text
    assert "β-hCG" in all_text


# ---------------------------------------------------------------------------
# EC-001 — _detect_section matches "FINDINGS :" (space before colon)
# ---------------------------------------------------------------------------

def test_detect_section_matches_space_before_colon():
    """EC-001: 'FINDINGS :' (space before colon) is matched by the \\s*: regex."""
    result = _detect_section("FINDINGS : consolidation in the right lower lobe.")
    assert result == "FINDINGS"
