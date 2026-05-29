# Test Plan — test_plan_be_embedder

## Module Under Test

`backend/embedder.py`

## Approach

All heavy dependencies (`torch`, `sentence_transformers`, `open_clip`, `PIL`)
are intercepted via `sys.modules` pre-population before `embedder` is
imported.  A `_MockTensor` class provides a numpy-backed stand-in for torch
tensors that supports all operations used inside `embed_images`.  No model
weights are downloaded; no GPU is required.  Tests run entirely offline.

---

## Mock Infrastructure

### `_MockTensor`
Numpy-backed class supporting: `.to(device)`, `.norm(dim, keepdim)`,
`__truediv__`, `.cpu()`, `.numpy()`, `.shape`.

### `_mock_torch`
`types.ModuleType` with:
- `cuda.is_available` → `False`
- `cuda.OutOfMemoryError` → custom `RuntimeError` subclass
- `no_grad()` → real `contextlib.nullcontext` or custom CM
- `stack(tensors)` → `_MockTensor(np.stack([t._data ...]))`

### `_mock_st` (sentence_transformers)
`_MockSentenceTransformer(name, device)` with `.encode(...)` that returns
`np.ones((n, 384), float32)` with per-row L2 normalisation when
`normalize_embeddings=True`.

### `_mock_open_clip`
`_mock_create_model_from_pretrained(name, device)` returns
`(_MockCLIPModel(), _mock_preprocess)`.  `_MockCLIPModel.encode_image(batch)`
returns `_MockTensor(np.ones((n, 512)))`.

### `_mock_pil` / `_mock_pil_image`
`_MockPILImage` with `.convert()` returning self.  Overridable `open()`
function for corrupted-image tests.

---

## `reset_singletons` Fixture (autouse)

Resets `embedder._text_model`, `embedder._image_model`,
`embedder._image_preprocess`, and call counters before/after every test.

---

## Test Cases

| ID | Class | Method | AC / Edge | Expected |
|----|-------|--------|-----------|----------|
| TC-001 | `TestEmptyGuard` | `test_tc001_embed_texts_empty_returns_zero_shape` | AC-4 | `shape == (0, 384)`, dtype `float32`, no model loaded |
| TC-002 | `TestEmptyGuard` | `test_tc002_embed_images_empty_returns_zero_shape` | AC-4 | `shape == (0, 512)`, dtype `float32`, no model loaded |
| TC-003 | `TestTextEmbedding` | `test_tc003_embed_texts_single_shape` | AC-1 | `shape == (1, 384)` |
| TC-004 | `TestTextEmbedding` | `test_tc004_embed_texts_batch_shape` | AC-1 | `shape == (3, 384)` for 3-item input |
| TC-005 | `TestTextEmbedding` | `test_tc005_embed_texts_dtype_float32` | AC-1 | `dtype == float32` |
| TC-006 | `TestTextEmbedding` | `test_tc006_embed_texts_vectors_l2_normalised` | AC-5 | Each row norm ≈ 1.0 (±1e-5) |
| TC-007 | `TestImageEmbedding` | `test_tc007_embed_images_single_shape` | AC-2 | `shape == (1, 512)` |
| TC-008 | `TestImageEmbedding` | `test_tc008_embed_images_batch_shape` | AC-2 | `shape == (2, 512)` for 2 paths |
| TC-009 | `TestImageEmbedding` | `test_tc009_embed_images_dtype_float32` | AC-2 | `dtype == float32` |
| TC-010 | `TestImageEmbedding` | `test_tc010_embed_images_vectors_l2_normalised` | AC-5 | Each row norm ≈ 1.0 (±1e-5) |
| TC-011 | `TestCorruptedImage` | `test_tc011_corrupted_image_warning_logged` | Edge | `WARNING` in caplog; result shape `(1, 512)` |
| TC-012 | `TestCorruptedImage` | `test_tc012_all_images_corrupt_returns_zero_shape` | Edge | `shape == (0, 512)` |
| TC-013 | `TestSingleton` | `test_tc013_text_model_loaded_only_once` | AC-6 | `_MockSentenceTransformer` constructor called exactly once for 2 `embed_texts` calls |
| TC-014 | `TestSingleton` | `test_tc014_image_model_loaded_only_once` | AC-6 | `create_model_from_pretrained` called exactly once for 2 `embed_images` calls |

---

## Scenarios

### TC-011 Corrupted Image
Override `_mock_pil_image.open` inside the test to raise `OSError` for one
path.  Verify `caplog` contains "Skipping unreadable image" (from the warning
in `embed_images`) and result has shape `(1, 512)` for the valid image.

### TC-013 Singleton
Reset `embedder._text_model = None`.  Track `_MockSentenceTransformer`
constructor calls via a counter.  Call `embed_texts` twice.  Assert counter == 1.

### TC-014 Singleton (images)
Reset `embedder._image_model = None`.  Track `create_model_from_pretrained`
call count.  Call `embed_images` twice.  Assert count == 1.

---

## Constraints

- No real model downloads; no GPU required; offline tests.
- `sys.modules` pre-population must occur before `import embedder`.
- `sys.path` setup at top of test file.
- File: `backend/tests/test_embedder.py`.
