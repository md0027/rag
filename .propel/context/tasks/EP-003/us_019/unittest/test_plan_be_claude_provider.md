# Test Plan — test_plan_be_claude_provider (US_019)

## Test File

`backend/tests/test_claude_provider.py`

## Test Strategy

- `BaseProvider` is tested as a structural check only (ABC enforcement).
- `ClaudeProvider` is tested with:
  - `patch("claude_provider.get_settings")` to inject a fake config (no real `.env` needed).
  - `patch("claude_provider.anthropic.Anthropic")` to inject a mock SDK client (no real API calls).
  - Real `Pillow` calls for image processing tests (using `io.BytesIO` synthetic PNG images — no disk I/O).
- `assemble_context` is pure Python + Pillow — no Anthropic SDK calls needed.
- `generate` is tested with a mock `_client`.

---

## Test Cases

### `BaseProvider` structural

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-001 | `test_base_provider_cannot_be_instantiated` | `BaseProvider()` raises `TypeError` (ABC with abstract methods). |
| TC-002 | `test_claude_provider_is_instance_of_base_provider` | `isinstance(ClaudeProvider(), BaseProvider)` is `True`. |

### `ClaudeProvider.supports_vision`

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-003 | `test_supports_vision_returns_true` | `provider.supports_vision()` returns `True`. |

### `ClaudeProvider.generate`

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-004 | `test_generate_calls_sdk_with_correct_args` | `messages.create` called with `model`, `max_tokens=8192`, `system`, `messages`. |
| TC-005 | `test_generate_returns_response_text` | Returns `response.content[0].text` string. |
| TC-006 | `test_generate_propagates_api_timeout_error` | Mock SDK raises `anthropic.APITimeoutError`; `generate` lets it propagate without wrapping. |

### `ClaudeProvider.assemble_context` — text blocks (AC-3)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-007 | `test_assemble_context_text_block_format` | Each text chunk becomes `{"type":"text","text":"<chunk> [source: folder/file, page N]"}`. |
| TC-008 | `test_assemble_context_text_cap_enforced` | 7 input chunks → only 5 text blocks in output. |

### `ClaudeProvider.assemble_context` — image blocks (AC-4)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-009 | `test_assemble_context_image_cap_enforced` | 5 image paths → only 3 image blocks in output. |
| TC-010 | `test_assemble_context_missing_image_skipped` | Path that doesn't exist → block not in output; no exception raised. |
| TC-011 | `test_assemble_context_image_block_structure` | Image block has `type="image"`, `source.type="base64"`, `source.media_type="image/png"`, `source.data` is non-empty string. |
| TC-012 | `test_assemble_context_image_resized_if_over_1024` | Synthetic 2048×2048 PNG → encoded image decoded back; verify longest dimension ≤ 1024. |
| TC-013 | `test_assemble_context_image_not_resized_if_small` | Synthetic 256×256 PNG → encoded image decoded back; verify dimensions unchanged. |

### `ClaudeProvider.assemble_context` — ordering and edge cases (AC-5)

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-014 | `test_assemble_context_images_before_text` | Image blocks come before text blocks in the returned list. |
| TC-015 | `test_assemble_context_empty_inputs` | Both lists empty → returns `[]`. |
| TC-016 | `test_assemble_context_zero_images_text_only` | No image paths → all blocks are text type. |

### `config.py` update

| ID | Name | What it verifies |
|----|------|-----------------|
| TC-017 | `test_config_claude_model_default` | `Settings(anthropic_api_key="sk-test", database_url="postgresql://x").claude_model == "claude-haiku-4-5-20251001"`. |

---

## Notes

- Synthetic PNG images are created in-memory with `PIL.Image.new("RGB", (W, H)) + io.BytesIO` — no temp files or disk I/O.
- `get_settings` is patched at the `claude_provider` module level so `__init__` never reads `.env`.
- `anthropic.Anthropic` is patched to avoid any HTTP call.
- `anthropic.APITimeoutError` — check if constructor requires positional args and construct accordingly in the mock.
