# Task 001 — Update ChatRequest Schema

**Story**: US_034 — POST /chat SSE Streaming Endpoint
**File**: `backend/schemas.py`
**Priority**: Must-do (blocks AC-1, AC-6)

## What to change

1. Add `session_id: str | None = None` field to `ChatRequest`
2. Change `provider: str = "claude"` → `provider: Literal["claude", "ollama", "gemini"] = "claude"`
3. Add message length validation: `message: Annotated[str, Field(max_length=4096)]`
   - Pydantic v2 `Field(max_length=4096)` triggers HTTP 422 automatically when exceeded (AC-6)

## Imports needed
```python
from typing import Annotated, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field
```

## Acceptance Criteria
- AC-1: ChatRequest validated with session_id and provider Literal
- AC-6: message ≤ 4096 chars → HTTP 422 if exceeded
