"""
embedder.py — BioMedBERT text embedder and BiomedCLIP image embedder.

Encodes text chunks into 384-dimensional BioMedBERT vectors via
``sentence-transformers`` and PNG images into 512-dimensional BiomedCLIP
vectors via ``open_clip``.  All output vectors are L2-normalised for
compatibility with pgvector ``vector_cosine_ops`` similarity search.

Both models are lazy-loaded and cached as module-level singletons so that
repeated calls within the same process do not reload the weights (AC-6).
All heavy imports (``torch``, ``sentence_transformers``, ``open_clip``,
``PIL``) are deferred to the first actual embedding call so that importing
this module does not incur start-up cost when embeddings are not needed.

Design traceability:
  FR-008  Embed text chunks into dense vectors for semantic retrieval
  FR-009  Embed extracted PNG images into dense vectors for multimodal retrieval
  TR-005  Text model: pritamdeka/S-PubMedBert-MS-MARCO (384-dim, float32)
  TR-006  Image model: microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224
          via open_clip (512-dim, float32)
"""

import logging
import os
from typing import List, Optional

import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_TEXT_MODEL_NAME: str = "pritamdeka/S-PubMedBert-MS-MARCO"
_IMAGE_MODEL_NAME: str = (
    "hf-hub:microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224"
)

_TEXT_DIM: int = 384
_IMAGE_DIM: int = 512

# ---------------------------------------------------------------------------
# Biomedical model allow-lists (AC-1, AC-2, AC-6 — US_039)
# ---------------------------------------------------------------------------
# These frozensets are the ONLY authoritative source of permitted embedding
# models. They are intentionally hardcoded (not in .env) so that no
# environment variable can bypass the constraint. Adding a new model requires
# a code change and PR review (OWASP A05 — Security Misconfiguration).

_ALLOWED_TEXT_MODELS: frozenset = frozenset(
    {"pritamdeka/S-PubMedBert-MS-MARCO"}
)
_ALLOWED_IMAGE_MODELS: frozenset = frozenset(
    {"hf-hub:microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224"}
)


def _validate_text_model(name: str) -> str:
    """Validate *name* against the biomedical text model allow-list (AC-1, AC-3).

    Strips leading/trailing whitespace before lookup to prevent trivial bypass
    via whitespace-padded env var values (AC edge case).

    Args:
        name: Model name string sourced from config / environment.

    Returns:
        The stripped model name when valid.

    Raises:
        ValueError: When *name* is not in :data:`_ALLOWED_TEXT_MODELS`.
    """
    name = name.strip()
    if name not in _ALLOWED_TEXT_MODELS:
        raise ValueError(
            f"Invalid text embedding model '{name}'. "
            "Only biomedical-tuned models are permitted. See config.py."
        )
    return name


def _validate_image_model(name: str) -> str:
    """Validate *name* against the BiomedCLIP image model allow-list (AC-2).

    Strips leading/trailing whitespace before lookup (edge case).

    Args:
        name: Model name string sourced from config / environment.

    Returns:
        The stripped model name when valid.

    Raises:
        ValueError: When *name* is not in :data:`_ALLOWED_IMAGE_MODELS`.
    """
    name = name.strip()
    if name not in _ALLOWED_IMAGE_MODELS:
        raise ValueError(
            f"Invalid image embedding model '{name}'. "
            "Only BiomedCLIP is permitted."
        )
    return name

# ---------------------------------------------------------------------------
# Module-level singletons (populated on first call)
# ---------------------------------------------------------------------------

_text_model = None        # sentence_transformers.SentenceTransformer instance
_image_model = None       # open_clip CLIP model instance
_image_preprocess = None  # open_clip inference-time preprocessing transform

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _get_device() -> str:
    """Return ``"cuda"`` when a GPU is available, otherwise ``"cpu"`` (AC-3)."""
    try:
        import torch  # noqa: PLC0415

        return "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


def _get_text_model():
    """Lazy-load and return the BioMedBERT SentenceTransformer singleton (AC-6).

    Reads the model name from ``config.get_settings().text_embedding_model`` and
    validates it against :data:`_ALLOWED_TEXT_MODELS` before loading (AC-1, AC-3).
    Catches ``torch.cuda.OutOfMemoryError`` on the first load attempt and
    automatically retries on CPU (edge case — CUDA present but VRAM
    insufficient).

    Raises:
        ValueError: When the configured model name is not in the biomedical allow-list.
        OSError: When the model weights cannot be downloaded.
    """
    global _text_model
    if _text_model is not None:
        return _text_model

    from sentence_transformers import SentenceTransformer  # noqa: PLC0415
    import torch  # noqa: PLC0415

    # Read model name from env var (TEXT_EMBEDDING_MODEL) with a safe default.
    # Validated against the hardcoded frozenset — no env var can expand it (AC-6).
    model_name = _validate_text_model(
        os.environ.get("TEXT_EMBEDDING_MODEL", _TEXT_MODEL_NAME)
    )
    device = _get_device()
    logger.info("Loading text model %s on %s.", model_name, device)
    try:
        _text_model = SentenceTransformer(model_name, device=device)
    except torch.cuda.OutOfMemoryError:
        logger.warning(
            "CUDA out of memory loading %s; retrying on CPU.", model_name
        )
        _text_model = SentenceTransformer(model_name, device="cpu")
    return _text_model


def _get_image_model():
    """Lazy-load and return the BiomedCLIP open_clip model singleton (AC-6).

    Reads the model name from ``config.get_settings().image_embedding_model`` and
    validates it against :data:`_ALLOWED_IMAGE_MODELS` before loading (AC-2).
    Returns a ``(model, preprocess)`` tuple.  The model is set to eval mode
    after loading to disable dropout and batch-norm in training mode.

    Catches ``torch.cuda.OutOfMemoryError`` and retries on CPU (edge case).

    Raises:
        ValueError: When the configured model name is not in the image allow-list.
        OSError: When the model weights cannot be downloaded.
    """
    global _image_model, _image_preprocess
    if _image_model is not None:
        return _image_model, _image_preprocess

    import open_clip  # noqa: PLC0415
    import torch  # noqa: PLC0415

    # Read model name from env var (IMAGE_EMBEDDING_MODEL) with a safe default.
    # Validated against the hardcoded frozenset — no env var can expand it (AC-6).
    model_name = _validate_image_model(
        os.environ.get("IMAGE_EMBEDDING_MODEL", _IMAGE_MODEL_NAME)
    )
    device = _get_device()
    logger.info("Loading image model %s on %s.", model_name, device)
    try:
        _image_model, _image_preprocess = open_clip.create_model_from_pretrained(
            model_name, device=device
        )
    except torch.cuda.OutOfMemoryError:
        logger.warning(
            "CUDA out of memory loading %s; retrying on CPU.", model_name
        )
        _image_model, _image_preprocess = open_clip.create_model_from_pretrained(
            model_name, device="cpu"
        )
    _image_model.eval()
    return _image_model, _image_preprocess


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def embed_texts(chunks: List[str]) -> np.ndarray:
    """Encode text chunks into L2-normalised BioMedBERT embeddings (FR-008, TR-005).

    Uses ``sentence-transformers`` with built-in batch encoding and
    ``normalize_embeddings=True`` for L2 normalisation in a single pass (AC-5).
    The model is lazy-loaded on the first non-empty call (AC-6).

    Args:
        chunks: List of non-empty text strings to embed.  Each string may be
            any length; strings exceeding the model's 512-token context window
            are silently truncated by ``sentence-transformers`` (edge case).

    Returns:
        ``np.ndarray`` of shape ``(len(chunks), 384)`` with ``float32`` dtype,
        where each row is a unit-norm vector (AC-1, AC-5).
        Returns shape ``(0, 384)`` for an empty list without loading the model
        (AC-4).

    Raises:
        OSError: When the model weights cannot be downloaded from the hub.
    """
    if not chunks:
        return np.empty((0, _TEXT_DIM), dtype=np.float32)

    model = _get_text_model()
    embeddings: np.ndarray = model.encode(
        chunks,
        batch_size=32,
        normalize_embeddings=True,  # L2-normalise each vector (AC-5)
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    return np.asarray(embeddings, dtype=np.float32)


def embed_images(image_paths: List[str]) -> np.ndarray:
    """Encode PNG images into L2-normalised BiomedCLIP embeddings (FR-009, TR-006).

    Images are preprocessed individually; any file that cannot be opened or
    decoded is skipped with a ``WARNING`` log entry so that a single corrupted
    file does not abort the entire batch (edge case — partial output).

    The full valid batch is processed in a single ``torch.no_grad()`` forward
    pass for efficiency.  Visual features are L2-normalised before returning
    (AC-5).

    Args:
        image_paths: Paths to PNG image files on local disk.

    Returns:
        ``np.ndarray`` of shape ``(n_valid, 512)`` with ``float32`` dtype,
        where each row is a unit-norm vector (AC-2, AC-5).
        Returns shape ``(0, 512)`` when *image_paths* is empty or all images
        fail to load, without raising (AC-4, edge case).

    Raises:
        OSError: When the model weights cannot be downloaded from the hub.
    """
    if not image_paths:
        return np.empty((0, _IMAGE_DIM), dtype=np.float32)

    import torch  # noqa: PLC0415
    from PIL import Image  # noqa: PLC0415

    model, preprocess = _get_image_model()
    device = next(model.parameters()).device

    tensors = []
    for path in image_paths:
        try:
            img = Image.open(path).convert("RGB")
            tensors.append(preprocess(img))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Skipping unreadable image %s: %s", path, exc)

    if not tensors:
        return np.empty((0, _IMAGE_DIM), dtype=np.float32)

    batch = torch.stack(tensors).to(device)
    with torch.no_grad():
        features = model.encode_image(batch)
        features = features / features.norm(dim=-1, keepdim=True)  # L2-normalise (AC-5)

    return features.cpu().numpy().astype(np.float32)


def embed_text_for_image_search(text: str) -> np.ndarray:
    """Encode a text query into a 512-dim BiomedCLIP vector for image retrieval (FR-009, TR-006).

    BiomedCLIP is a CLIP-based model whose text and image encoders share a
    512-dimensional latent space.  Encoding the user's query with the CLIP text
    encoder produces a vector that can be directly compared against the
    image embeddings stored in ``{folder}_image_vectors`` tables via cosine
    similarity (cross-modal retrieval).

    This is distinct from :func:`embed_texts`, which uses the BioMedBERT text
    model to produce 384-dim vectors for *text chunk* retrieval only.

    Args:
        text: User query string.  Empty strings are not permitted and will
            raise ``ValueError``.

    Returns:
        ``np.ndarray`` of shape ``(512,)`` with ``float32`` dtype; L2-normalised
        to a unit vector matching the image vector index (AC-5).

    Raises:
        ValueError: If *text* is empty.
        OSError: When the BiomedCLIP model weights cannot be downloaded.
    """
    if not text:
        raise ValueError("text must not be empty for image search embedding.")

    import open_clip  # noqa: PLC0415
    import torch  # noqa: PLC0415

    model, _ = _get_image_model()
    device = next(model.parameters()).device

    tokenizer = open_clip.get_tokenizer(_IMAGE_MODEL_NAME)
    tokens = tokenizer([text]).to(device)

    with torch.no_grad():
        features = model.encode_text(tokens)
        features = features / features.norm(dim=-1, keepdim=True)  # L2-normalise

    return features.cpu().numpy().astype(np.float32)[0]
