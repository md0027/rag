# Task - task_001_be_pydantic_schemas

## Requirement Reference
- User Story: US_026
- Story Location: .propel/context/tasks/EP-005/us_026/us_026.md
- Acceptance Criteria:
    - AC-1: `ChatRequest(message: str, folders: list[str], modality: Literal["text","images","both"] = "both", provider: str = "claude")`, `IngestRequest(folder_path: str)`, `FolderRegisterRequest(path: str)` — all Pydantic v2 `BaseModel`; invalid payloads return HTTP 422 automatically
    - AC-2: `IngestStatusResponse`, `FolderMeta`, `FolderListResponse` — all Pydantic v2 `BaseModel`; used as FastAPI `response_model`
    - AC-6: All request/response models use `model_config = ConfigDict(frozen=True, extra="forbid")`; field mutation raises `AttributeError`
- Edge Cases:
    - Extra fields in request body → HTTP 422 (extra="forbid")
    - `folders: []` is valid schema — no schema-level validation against empty list
    - `eta_seconds: null` serialised as JSON `null`
    - `modality` must be one of "text", "images", "both" — other values raise HTTP 422

## Design References (Frontend Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **UI Impact** | No |
| **Figma URL** | N/A |
| **Wireframe Status** | N/A |
| **Wireframe Type** | N/A |
| **Wireframe Path/URL** | N/A |
| **Screen Spec** | N/A |
| **UXR Requirements** | N/A |
| **Design Tokens** | N/A |

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Backend | Python | 3.11 |
| Backend | FastAPI | 0.115.0 |
| Backend | Pydantic v2 | 2.9.2 |

## AI References (AI Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **AI Impact** | No |
| **AIR Requirements** | N/A |
| **AI Pattern** | N/A |
| **Prompt Template Path** | N/A |
| **Guardrails Config** | N/A |
| **Model Provider** | N/A |

## Task Overview

Create `backend/schemas.py` containing all Pydantic v2 request and response models consumed by the FastAPI routers. All models use `ConfigDict(frozen=True, extra="forbid")` to enforce immutability and reject unknown fields.

## Dependent Tasks

None.

## Impacted Components

- **CREATE** `backend/schemas.py` — all request and response Pydantic v2 models

## Implementation Plan

1. Create `backend/schemas.py`
2. Define `ChatRequest` with `message: str`, `folders: list[str]`, `modality: Literal["text","images","both"] = "both"`, `provider: str = "claude"`
3. Define `IngestRequest` with `folder_path: str`
4. Define `FolderRegisterRequest` with `path: str`
5. Define `IngestStatusResponse` with `folder_name: str`, `percentage: float`, `files_done: int`, `files_total: int`, `eta_seconds: float | None`, `error_count: int`
6. Define `FolderMeta` with `name: str`, `path: str`, `file_count: int`, `size_bytes: int`, `status: str`
7. Define `FolderListResponse` with `folders: list[FolderMeta]`
8. Apply `model_config = ConfigDict(frozen=True, extra="forbid")` to every model

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | `backend/schemas.py` | All Pydantic v2 request and response models |

## Implementation Checklist

- [ ] `ChatRequest` — all four fields with correct types and defaults; `Literal` for modality
- [ ] `IngestRequest` — `folder_path: str`
- [ ] `FolderRegisterRequest` — `path: str`
- [ ] `IngestStatusResponse` — six fields; `eta_seconds: float | None`
- [ ] `FolderMeta` — five fields
- [ ] `FolderListResponse` — `folders: list[FolderMeta]`
- [ ] `ConfigDict(frozen=True, extra="forbid")` on every model
- [ ] Module-level docstring referencing US_026 and AC numbers
