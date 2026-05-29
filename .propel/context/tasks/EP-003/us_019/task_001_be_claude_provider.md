# Task: task_001_be_claude_provider

## Summary

Implement `backend/base_provider.py` (abstract BaseProvider interface, EP-005 prerequisite) and
`backend/claude_provider.py` (ClaudeProvider — multimodal Claude prompt assembly and AI generation for US_019).

## UI Impact

No

## Public API

| Symbol | AC |
|--------|----|
| `BaseProvider` (ABC) in `base_provider.py` | AC-6 |
| `ClaudeProvider(BaseProvider)` in `claude_provider.py` | AC-6 |
| `ClaudeProvider.supports_vision() -> bool` | AC-6 |
| `ClaudeProvider.generate(messages, system) -> str` | AC-1, AC-2 |
| `assemble_context(text_chunks, image_paths) -> list[dict]` | AC-3, AC-4, AC-5 |

## Design

### `base_provider.py` (EP-005 interface)

Abstract base class with two abstract methods:
- `generate(messages: list[dict], system: str) -> str`
- `supports_vision() -> bool`

No constructor logic — subclasses own their own init.

### `claude_provider.py`

#### `ClaudeProvider.__init__`
- Reads `api_key` from `get_settings().anthropic_api_key`.
- Reads `model` from `get_settings().claude_model` (new optional config field, defaults to `"claude-haiku-4-5-20251001"`).
- Instantiates `anthropic.Anthropic(api_key=api_key)`.

#### `assemble_context(text_chunks, image_paths)` (AC-3, AC-4, AC-5)
1. Cap: `text_chunks[:5]`, `image_paths[:3]`.
2. For each image path (up to 3):
   - Skip silently if file does not exist (`os.path.exists` check).
   - Open with `Pillow`, resize so max dimension ≤ 1024px (aspect-ratio-preserving `thumbnail`).
   - Encode to base64 PNG in-memory (`io.BytesIO`).
   - Append `{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "<b64>"}}`
3. For each text chunk (up to 5):
   - Append `{"type": "text", "text": "<chunk_text> [source: folder_name/source_file, page page_num]"}`
4. Returns the content block list.

#### `generate(messages, system)` (AC-1, AC-2)
- Calls `self._client.messages.create(model=..., max_tokens=8192, system=system, messages=messages)`.
- Returns `response.content[0].text`.
- Does not wrap `anthropic.APITimeoutError` (let it propagate — circuit breaker handles it upstream).

### `config.py` update

Add optional field `claude_model` to `Settings`:
```python
claude_model: str = Field(
    default="claude-haiku-4-5-20251001",
    description="Claude model identifier used by ClaudeProvider.",
)
```

### Edge Cases

| Edge case | Handling |
|-----------|----------|
| Image file missing | `os.path.exists` check; skip, continue |
| Zero images + zero chunks | Empty content list returned; `generate` proceeds text-only |
| Images only, no text | Content list has only image blocks |
| `assemble_context` called with >5 chunks / >3 images | Silently sliced |
| `APITimeoutError` | Propagated; not wrapped |

## Implementation Checklist

- [ ] Create `backend/base_provider.py` with `BaseProvider` ABC
- [ ] Update `config.py` to add `claude_model` optional field
- [ ] Create `backend/claude_provider.py` with `ClaudeProvider`
- [ ] Implement `assemble_context` — image resize + base64 + text block assembly
- [ ] Implement `generate` — Anthropic SDK call, return text
- [ ] Guard: skip missing image files silently
- [ ] Top-N caps: `[:5]` text, `[:3]` images

## Traceability

| Field | Value |
|-------|-------|
| Story | US_019 |
| Epic  | EP-003 |
| ACs covered | AC-1, AC-2, AC-3, AC-4, AC-5, AC-6 |
| Requirement tags | FR-026, FR-027, AIR-001, AIR-003, TR-007 |
