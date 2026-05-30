"""
config.py — Application configuration for the Radiology RAG backend.

Uses pydantic-settings to load and validate environment variables from the .env file.
Raises a descriptive ValidationError on startup if required variables are missing,
preventing cryptic crashes downstream (US_002 edge case).
"""

import logging
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

# Cloud-hosted database domains forbidden by NFR-010 (US_037 AC-4)
_REMOTE_DB_HOSTS: tuple[str, ...] = (
    "amazonaws.com",
    "azure.com",
    "supabase.io",
    "neon.tech",
)


class Settings(BaseSettings):
    """All environment variables consumed by the backend.

    Required fields have no default and will raise ValidationError if absent.
    Optional fields carry safe defaults for local development.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Required ──────────────────────────────────────────────────────────────
    anthropic_api_key: str = Field(..., description="Anthropic API key for Claude access.")
    database_url: str = Field(
        ...,
        description="PostgreSQL DSN — postgresql://user:pass@host:port/dbname",
    )

    # ── Optional with defaults ─────────────────────────────────────────────────
    sqlite_path: str = Field(
        default="data/ingestion_state.db",
        description="Path for ingestion state SQLite database.",
    )
    claude_model: str = Field(
        default="claude-haiku-4-5-20251001",
        description="Claude model identifier used by ClaudeProvider.",
    )
    max_output_tokens: int = Field(
        default=8192,
        description=(
            "Hard ceiling on Claude response tokens (AC-4, US_023). "
            "Values above 8192 are silently clamped to 8192 at the call site."
        ),
    )
    custom_system_prompt: str | None = Field(
        default=None,
        description=(
            "Override the default system prompt. Must contain all four safety guardrail "
            "clauses; ConfigurationError is raised at startup if any clause is missing."
        ),
    )
    allowed_base_path: str = Field(
        default="/home",
        description="Root path allowed for folder registration (path-traversal guard).",
    )
    vite_api_url: str = Field(
        default="http://localhost:8000",
        description="Backend URL used by the Vite dev server.",
    )

    # ── Embedding model selection (US_039, FR-053/FR-054) ────────────────────
    # Must be validated against the biomedical allow-list in embedder.py.
    # Changing these values requires a code review of the allow-list frozensets.
    # Env var names: TEXT_EMBEDDING_MODEL, IMAGE_EMBEDDING_MODEL
    text_embedding_model: str = Field(
        default="pritamdeka/S-PubMedBert-MS-MARCO",
        description=(
            "Text embedding model name. Must be in the biomedical allow-list "
            "defined in embedder.py (US_039 AC-1/AC-3)."
        ),
    )
    image_embedding_model: str = Field(
        default="hf-hub:microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224",
        description=(
            "Image embedding model name. Must be BiomedCLIP — validated against "
            "the allow-list in embedder.py (US_039 AC-2)."
        ),
    )

    # ── RAG pipeline tunable parameters (AC-6, US_025, NFR-014) ──────────────
    chunk_size: int = Field(
        default=512,
        description="Text chunk size in tokens for ingestion splitting.",
    )
    overlap: int = Field(
        default=50,
        description="Token overlap between consecutive text chunks.",
    )
    top_k_text: int = Field(
        default=5,
        description="Number of top-k text chunks retrieved per query.",
    )
    top_k_images: int = Field(
        default=3,
        description="Number of top-k image results retrieved per query.",
    )
    model_name: str = Field(
        default="claude-haiku-4-5-20251001",
        description="Canonical model name used for display and registry lookup.",
    )
    max_images: int = Field(
        default=3,
        description="Maximum number of images included in a single context assembly.",
    )
    hnsw_m: int = Field(
        default=16,
        description="HNSW index M parameter (connections per node).",
    )
    hnsw_ef_construction: int = Field(
        default=64,
        description="HNSW index ef_construction parameter (candidate list size during build).",
    )

    # ── Provider-specific config (US_025, EP-005) ─────────────────────────────
    active_provider: str = Field(
        default="claude",
        description="Active AI provider name for ProviderRegistry lookup.",
    )
    ollama_base_url: str = Field(
        default="http://localhost:11434",
        description="Base URL of the local Ollama server.",
    )
    ollama_model: str = Field(
        default="llama3.2",
        description="Ollama model tag to use for generation.",
    )
    gemini_api_key: str | None = Field(
        default=None,
        description="Google AI Studio API key for Gemini provider.",
    )
    gemini_model: str = Field(
        default="gemini-1.5-flash",
        description="Google Gemini model name.",
    )

    # ── Validators ────────────────────────────────────────────────────────────
    @field_validator("anthropic_api_key")
    @classmethod
    def anthropic_key_must_not_be_placeholder(cls, v: str) -> str:
        if v.lower().startswith("your-"):
            raise ValueError(
                "ANTHROPIC_API_KEY still contains the placeholder value. "
                "Replace it in your .env file with a real key."
            )
        return v

    @field_validator("database_url")
    @classmethod
    def database_url_must_be_postgresql(cls, v: str) -> str:
        if not v.startswith("postgresql://") and not v.startswith("postgres://"):
            raise ValueError(
                "DATABASE_URL must start with 'postgresql://' or 'postgres://'."
            )
        v_lower = v.lower()
        for host in _REMOTE_DB_HOSTS:
            if host in v_lower:
                raise ValueError(
                    f"DATABASE_URL targets a remote cloud host ({host}) — "
                    "violates NFR-010 local data requirement."
                )
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached singleton Settings instance.

    Using lru_cache ensures .env is read once per process, not on every request.
    Call `get_settings.cache_clear()` in tests to reset between test cases.
    """
    try:
        return Settings()
    except Exception as exc:
        logger.critical(
            "Application configuration is invalid — cannot start. Details: %s", exc
        )
        raise
