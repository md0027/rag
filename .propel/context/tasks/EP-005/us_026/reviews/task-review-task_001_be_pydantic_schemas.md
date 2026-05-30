# Task Review — task_001_be_pydantic_schemas

## Review Summary

| Dimension | Assessment |
|-----------|------------|
| AC coverage | ✅ AC-1, AC-2, AC-6 fully addressed |
| Edge cases | ✅ extra="forbid" and frozen=True applied |
| Schema completeness | ✅ All 7 models present with correct fields |
| Pydantic v2 compliance | ✅ Uses `ConfigDict`, `BaseModel`, `Literal` from pydantic v2 API |
| Immutability | ✅ `frozen=True` prevents field mutation post-validation |

## Files Reviewed

| File | Status |
|------|--------|
| `backend/schemas.py` | ✅ Correct |

## AC Verification

| AC | Requirement | Implementation | Status |
|----|-------------|----------------|--------|
| AC-1 | `ChatRequest`, `IngestRequest`, `FolderRegisterRequest` as Pydantic v2 models; invalid → 422 | All three defined with `BaseModel`; FastAPI auto-validates | ✅ |
| AC-2 | `IngestStatusResponse`, `FolderMeta`, `FolderListResponse` as Pydantic v2 response models | All three defined; `eta_seconds: float \| None` correct | ✅ |
| AC-6 | All models `frozen=True, extra="forbid"` | `_FROZEN_FORBID = ConfigDict(frozen=True, extra="forbid")` applied to all seven models | ✅ |

## Edge Case Verification

| Edge Case | Implementation | Status |
|-----------|----------------|--------|
| Extra fields in request body → HTTP 422 | `extra="forbid"` on all models | ✅ |
| `folders: []` is valid | No min-length constraint on list; schema allows empty | ✅ |
| `eta_seconds: null` → JSON `null` | `float \| None` field; pydantic v2 serialises `None` → `null` | ✅ |
| Invalid `modality` → HTTP 422 | `Literal["text", "images", "both"]` — unknown values fail validation | ✅ |

## Notes

- `_FROZEN_FORBID` shared `ConfigDict` instance is safe — Pydantic reads the config at class definition time, not at runtime.
- `FolderMeta` is not a top-level API model (no endpoint returns it directly), but is correctly nested inside `FolderListResponse.folders`.
