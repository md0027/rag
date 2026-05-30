"""
test_schemas.py — Unit tests for Pydantic v2 API schemas (US_026, AC-1, AC-2, AC-6).

Coverage:
  TS-SC-001  ChatRequest valid with defaults
  TS-SC-002  ChatRequest all fields explicit
  TS-SC-003  ChatRequest invalid modality → ValidationError
  TS-SC-004  ChatRequest extra field → ValidationError (extra="forbid")
  TS-SC-005  ChatRequest frozen → AttributeError on mutation
  TS-SC-006  IngestRequest valid
  TS-SC-007  IngestRequest extra field → ValidationError
  TS-SC-008  FolderRegisterRequest valid
  TS-SC-009  IngestStatusResponse eta_seconds=None → JSON null
  TS-SC-010  IngestStatusResponse valid all fields
  TS-SC-011  FolderMeta valid
  TS-SC-012  FolderListResponse empty folders list is valid
  TS-SC-013  FolderListResponse nested model_validate round-trip
  TS-SC-014  ChatRequest empty folders list is valid (edge case)
"""

import json

import pytest
from pydantic import ValidationError

from schemas import (
    ChatRequest,
    FolderListResponse,
    FolderMeta,
    FolderRegisterRequest,
    IngestRequest,
    IngestStatusResponse,
)


# ---------------------------------------------------------------------------
# TS-SC-001 — ChatRequest valid with defaults
# ---------------------------------------------------------------------------


def test_chat_request_valid_defaults():
    """TS-SC-001: Required fields only → defaults applied for modality and provider."""
    req = ChatRequest(message="What is PE?", folders=["radiology"])
    assert req.message == "What is PE?"
    assert req.folders == ["radiology"]
    assert req.modality == "both"
    assert req.provider == "claude"


# ---------------------------------------------------------------------------
# TS-SC-002 — ChatRequest all fields explicit
# ---------------------------------------------------------------------------


def test_chat_request_all_fields():
    """TS-SC-002: All four fields set explicitly → model validates."""
    req = ChatRequest(
        message="Describe CT findings",
        folders=["chest", "abdomen"],
        modality="images",
        provider="ollama",
    )
    assert req.modality == "images"
    assert req.provider == "ollama"
    assert req.folders == ["chest", "abdomen"]


# ---------------------------------------------------------------------------
# TS-SC-003 — ChatRequest invalid modality → ValidationError
# ---------------------------------------------------------------------------


def test_chat_request_invalid_modality():
    """TS-SC-003: modality='video' is not in Literal → ValidationError."""
    with pytest.raises(ValidationError, match="modality"):
        ChatRequest(message="q", folders=[], modality="video")  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# TS-SC-004 — ChatRequest extra field → ValidationError (extra="forbid")
# ---------------------------------------------------------------------------


def test_chat_request_extra_field_forbidden():
    """TS-SC-004: Extra field 'debug' in body → ValidationError (extra=forbid)."""
    with pytest.raises(ValidationError):
        ChatRequest(message="q", folders=[], debug=True)  # type: ignore[call-arg]


# ---------------------------------------------------------------------------
# TS-SC-005 — ChatRequest frozen → mutation raises AttributeError
# ---------------------------------------------------------------------------


def test_chat_request_frozen_raises_on_mutation():
    """TS-SC-005: Attempting to mutate a field on a frozen model raises an error."""
    req = ChatRequest(message="q", folders=[])
    with pytest.raises((AttributeError, ValidationError)):
        req.provider = "ollama"  # type: ignore[misc]


# ---------------------------------------------------------------------------
# TS-SC-006 — IngestRequest valid
# ---------------------------------------------------------------------------


def test_ingest_request_valid():
    """TS-SC-006: Valid folder_path → IngestRequest validates."""
    req = IngestRequest(folder_path="/data/radiology")
    assert req.folder_path == "/data/radiology"


# ---------------------------------------------------------------------------
# TS-SC-007 — IngestRequest extra field → ValidationError
# ---------------------------------------------------------------------------


def test_ingest_request_extra_forbidden():
    """TS-SC-007: Extra field in IngestRequest → ValidationError."""
    with pytest.raises(ValidationError):
        IngestRequest(folder_path="/data", recursive=True)  # type: ignore[call-arg]


# ---------------------------------------------------------------------------
# TS-SC-008 — FolderRegisterRequest valid
# ---------------------------------------------------------------------------


def test_folder_register_request_valid():
    """TS-SC-008: Valid path → FolderRegisterRequest validates."""
    req = FolderRegisterRequest(path="/home/data")
    assert req.path == "/home/data"


# ---------------------------------------------------------------------------
# TS-SC-009 — IngestStatusResponse eta_seconds=None → JSON null
# ---------------------------------------------------------------------------


def test_ingest_status_response_eta_none_serialises_to_null():
    """TS-SC-009: eta_seconds=None → Pydantic v2 serialises to JSON null."""
    resp = IngestStatusResponse(
        folder_name="chest",
        percentage=25.0,
        files_done=5,
        files_total=20,
        eta_seconds=None,
        error_count=0,
    )
    json_str = resp.model_dump_json()
    parsed = json.loads(json_str)
    assert parsed["eta_seconds"] is None


# ---------------------------------------------------------------------------
# TS-SC-010 — IngestStatusResponse all fields valid
# ---------------------------------------------------------------------------


def test_ingest_status_response_all_fields():
    """TS-SC-010: All six fields → model_validate passes."""
    data = {
        "folder_name": "abdomen",
        "percentage": 50.0,
        "files_done": 10,
        "files_total": 20,
        "eta_seconds": 30.5,
        "error_count": 1,
    }
    resp = IngestStatusResponse.model_validate(data)
    assert resp.percentage == 50.0
    assert resp.eta_seconds == 30.5
    assert resp.error_count == 1


# ---------------------------------------------------------------------------
# TS-SC-011 — FolderMeta valid
# ---------------------------------------------------------------------------


def test_folder_meta_valid():
    """TS-SC-011: All five fields → FolderMeta validates."""
    meta = FolderMeta(
        name="chest",
        path="/data/chest",
        file_count=42,
        size_bytes=10_485_760,
        status="ready",
    )
    assert meta.name == "chest"
    assert meta.file_count == 42


# ---------------------------------------------------------------------------
# TS-SC-012 — FolderListResponse empty folders list is valid
# ---------------------------------------------------------------------------


def test_folder_list_response_empty_list():
    """TS-SC-012: folders=[] is a valid FolderListResponse."""
    resp = FolderListResponse(folders=[])
    assert resp.folders == []


# ---------------------------------------------------------------------------
# TS-SC-013 — FolderListResponse nested model_validate round-trip
# ---------------------------------------------------------------------------


def test_folder_list_response_nested_round_trip():
    """TS-SC-013: Nested FolderMeta round-trips through model_validate."""
    data = {
        "folders": [
            {
                "name": "brain",
                "path": "/data/brain",
                "file_count": 10,
                "size_bytes": 2048,
                "status": "ingesting",
            }
        ]
    }
    resp = FolderListResponse.model_validate(data)
    assert len(resp.folders) == 1
    assert resp.folders[0].name == "brain"
    assert resp.folders[0].status == "ingesting"


# ---------------------------------------------------------------------------
# TS-SC-014 — ChatRequest empty folders list is valid (edge case)
# ---------------------------------------------------------------------------


def test_chat_request_empty_folders_valid():
    """TS-SC-014: folders=[] is valid schema — not a schema validation concern."""
    req = ChatRequest(message="Tell me about the image", folders=[])
    assert req.folders == []
