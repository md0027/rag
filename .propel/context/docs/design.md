---
post_title: "Architecture Design - Multimodal RAG for Radiologist Study Notes"
author1: "ShaukathAhmed"
post_slug: "radiology-rag-design"
ai_note: "AI-assisted architecture design specification"
summary: "Architecture design for a multimodal RAG system with pgvector, BioMedBERT, BiomedCLIP, Claude vision API, FastAPI backend, and React 18 frontend."
post_date: "2026-05-28"
---

## Project Overview

A production-ready Multimodal Retrieval-Augmented Generation (RAG) system for radiology students to semantically search GB-scale study notes containing text and medical images (X-rays, CT scans, MRI slices). The system ingests multiple subject folders in parallel, embeds content with biomedical-tuned models, stores vectors in PostgreSQL with pgvector, and generates cited answers via Claude vision API. Target users are radiology students and residents studying from personal note collections on a local machine.

## Architecture Goals

- Architecture Goal 1: Enable sub-second semantic search across millions of text and image vectors partitioned by subject folder
- Architecture Goal 2: Provide resume-safe, parallel ingestion that handles GB-scale document corpora with per-file error isolation
- Architecture Goal 3: Deliver real-time streaming answers with verifiable source citations (folder, file, page) via multimodal RAG
- Architecture Goal 4: Maintain strict data locality — all storage local, only Anthropic API receives query context for generation
- Architecture Goal 5: Support runtime LLM provider switching (Claude, Ollama, Gemini) without re-indexing or code changes
- Architecture Goal 6: Minimise operational cost via prompt caching, cheapest model tier, and free locally-run embedding models

## Non-Functional Requirements

### Performance

- NFR-001: System MUST return end-to-end query responses (embed + retrieve + generate first token) within 3 seconds under normal API latency conditions
- NFR-002: System MUST ingest a 300MB folder of mixed PDFs, Word docs, and text files using up to 4 parallel worker threads without exceeding 16GB peak memory
- NFR-003: System MUST execute vector similarity search (top-k=5 text, top-k=3 images) against a single folder table of up to 500,000 vectors in under 500ms using HNSW indexing
- NFR-004: System MUST deliver SSE streaming tokens to the frontend within 200ms of receiving them from the upstream LLM API

### Scalability

- NFR-005: System MUST support a total corpus size of 10GB+ across an unlimited number of registered subject folders without architectural changes
- NFR-006: System MUST process up to 4 folders concurrently via ThreadPoolExecutor, with each folder's ingestion running independently

### Reliability

- NFR-007: System MUST resume interrupted ingestion from the last fully completed file, identified by SHA-256 file hash, without re-processing completed files
- NFR-008: System MUST isolate file-level errors (corrupt PDFs, unreadable images, OCR failures) so that a single file failure does not halt ingestion of the remaining files in a folder

### Security

- NFR-009: System MUST load the Anthropic API key exclusively from a .env file and never log, display, or include it in API responses
- NFR-010: System MUST store all documents, extracted images, and vector data locally; no data shall be transmitted to external services except the Anthropic API for generation
- NFR-011: System MUST bind PostgreSQL to localhost only within the Docker network and not expose port 5432 to the host network beyond Docker Compose's internal networking

### Availability

- NFR-012: System MUST start all three services (PostgreSQL, FastAPI backend, React frontend) with a single `docker-compose up` command and be fully operational within 60 seconds of container readiness

### Maintainability

- NFR-013: System MUST implement a provider abstraction layer so that adding a new LLM provider requires only creating a single new provider class implementing the base interface, with no changes to retrieval or frontend code
- NFR-014: System MUST externalise all tunable parameters (chunk size, overlap, top_k, model name, max images per query, HNSW parameters) into a single config.py file

### Usability

- NFR-015: System MUST display per-folder ingestion progress (percentage, files done, ETA, error count) updated at least every 2 seconds in the React UI

### Compliance

- NFR-016: System MUST display a persistent, non-dismissible disclaimer banner in the UI: "For personal study only. Not a clinical diagnostic tool."

## Data Requirements

### Data Structures

- DR-001: System MUST store text embeddings as `vector(384)` columns in per-folder PostgreSQL tables named `{folder_name}_text_vectors`, with columns: id (BIGSERIAL PK), embedding, chunk_text (TEXT NOT NULL), source_file (TEXT NOT NULL), page_num (INT), section (TEXT), folder_name (TEXT NOT NULL), file_hash (TEXT), created_at (TIMESTAMPTZ)
- DR-002: System MUST store image embeddings as `vector(512)` columns in per-folder PostgreSQL tables named `{folder_name}_image_vectors`, with columns: id (BIGSERIAL PK), embedding, image_path (TEXT NOT NULL), source_file (TEXT NOT NULL), page_num (INT), folder_name (TEXT NOT NULL), created_at (TIMESTAMPTZ)
- DR-003: System MUST maintain an ingestion state database in SQLite with table `ingestion_state` containing: folder_name (TEXT), file_path (TEXT), file_hash (TEXT), status (TEXT: pending/in_progress/done/error), chunks_done (INT), total_chunks (INT), started_at (TEXT), completed_at (TEXT)
- DR-004: System MUST store a folder registry in SQLite with table `registered_folders` containing: name (TEXT PK), path (TEXT UNIQUE), size_bytes (INT), file_count (INT), index_status (TEXT: pending/indexing/indexed/error), created_at (TEXT)

### Data Integrity

- DR-005: System MUST compute SHA-256 hashes for every ingested file and use the hash as the deduplication key — files with matching hash and status "done" shall be skipped during re-ingestion
- DR-006: System MUST create separate text and image vector tables per registered folder, ensuring data isolation so that deleting a folder's index requires only dropping its two tables

### Data Indexing

- DR-007: System MUST create HNSW indexes on all vector columns with parameters m=16 and ef_construction=64 using `vector_cosine_ops` operator class for approximate nearest-neighbour search
- DR-008: System MUST create GIN indexes using `to_tsvector('english', chunk_text)` on all text vector tables to enable PostgreSQL full-text search for hybrid retrieval

### Data Retention

- DR-009: System MUST store extracted images as PNG files on local disk at `data/extracted_images/{folder_name}/` with filenames derived from source file and page number, retaining them indefinitely until the user manually deletes them

### Data Migration

- DR-010: System MUST dynamically create per-folder pgvector tables and indexes at ingestion time via DDL statements in `pgvector_store.py`, requiring no manual schema migration for new folders

### Domain Entities

- **TextVector**: Represents a chunked text segment with its BioMedBERT embedding. Attributes: id, embedding (384d), chunk_text, source_file, page_num, section (FINDINGS/IMPRESSION/TECHNIQUE/HISTORY/CONCLUSION), folder_name, file_hash, created_at. One-to-many relationship with source PDF pages.
- **ImageVector**: Represents an extracted medical image with its BiomedCLIP embedding. Attributes: id, embedding (512d), image_path, source_file, page_num, folder_name, created_at. One-to-many relationship with source PDF pages.
- **IngestionState**: Tracks per-file ingestion progress. Attributes: folder_name, file_path, file_hash (SHA-256), status (pending/in_progress/done/error), chunks_done, total_chunks, started_at, completed_at. One-to-one relationship with each source file.
- **RegisteredFolder**: Represents a subject folder registered for indexing. Attributes: name, path, size_bytes, file_count, index_status, created_at. One-to-many relationship with IngestionState records and TextVector/ImageVector tables.
- **ChatMessage**: Represents a single user or assistant message in the chat. Attributes: role (user/assistant), content (markdown), sources (list of cited chunks), images (list of cited image paths), timestamp.
- **ConversationSession**: In-memory session holding conversation state. Attributes: messages (last 5 user-assistant pairs), provider (claude/ollama/gemini), selected_folders (list), modality_filter (text/images/both).

## AI Consideration

**Status:** Applicable

**Rationale:** spec.md contains 3 `[AI-CANDIDATE]` and 7 `[HYBRID]` tagged requirements. Core functionality (multimodal Q&A, semantic search, conversation memory, source citation) relies on GenAI capabilities.

**AI Fit Classification:**

| Feature | AI Fit Score (1-5) | Classification | Rationale |
|---------|-------------------|----------------|-----------|
| Multimodal Q&A over study notes | 5 | HIGH-FIT | NLU, document Q&A, citation generation, conversational |
| Text embedding (BioMedBERT) | 4 | HIGH-FIT | Semantic vector encoding for domain-specific retrieval |
| Image embedding (BiomedCLIP) | 4 | HIGH-FIT | Cross-modal embedding for medical image retrieval |
| OCR on scanned pages | 3 | HYBRID | AI-based text extraction integrated into deterministic pipeline |
| Semantic text search | 4 | HIGH-FIT | Vector similarity for meaning-based document retrieval |
| Semantic image search | 4 | HIGH-FIT | Cross-modal vector retrieval for medical images |
| Hybrid search (vector + FTS) | 3 | HYBRID | AI embeddings combined with deterministic full-text scoring |
| Conversation memory | 4 | HIGH-FIT | Context window management for follow-up reasoning |
| Source citation generation | 4 | HIGH-FIT | AI extracts and attributes sources from provided context |
| Provider switching | 2 | LOW-FIT | Deterministic abstraction layer, no AI logic |

## AI Requirements

### AI Functional Requirements

- AIR-001: System MUST generate natural language answers from retrieved text chunks and images using the RAG pattern, with Claude claude-haiku-4-5-20251001 as the primary model (traces to NFR-001, FR-026)
- AIR-002: System MUST provide source citations in every generated response, formatted as "[folder_name/filename, page X]" for each claim, by instructing the model via system prompt (traces to NFR-016, FR-028)
- AIR-003: System MUST assemble multimodal context by combining up to 5 text chunks and up to 3 base64-encoded images (resized to max 1024px) into the Claude messages array with vision enabled (traces to NFR-002, FR-026, FR-027)
- AIR-004: System MUST maintain conversation memory of the last 5 user-assistant exchange pairs per session and include them in subsequent API calls for follow-up question support (traces to FR-029)
- AIR-005: System MUST fallback to text-only response when no relevant images are found or when the selected provider does not support vision (traces to NFR-008)

### AI Quality Requirements

- AIR-Q01: System MUST instruct the model via system prompt to answer ONLY from the provided context and never fabricate information not present in the retrieved chunks, maintaining hallucination rate below 5% on manual evaluation (traces to NFR-016)
- AIR-Q02: System MUST achieve p95 latency of under 5 seconds for complete AI response generation (excluding streaming render time) under normal API conditions (traces to NFR-001)
- AIR-Q03: System MUST enforce that every factual claim in a response includes a source citation; responses without citations for any claim shall be flagged by the system prompt instructions (traces to AIR-002)

### AI Safety Requirements

- AIR-S01: System MUST instruct the model via system prompt to never provide clinical diagnoses, treatment recommendations, or prognostic statements — only summarise and cite the user's own notes (traces to NFR-016)
- AIR-S02: System MUST restrict model responses to the provided context only (no external knowledge), enforced via system prompt: "Answer ONLY from the provided context" (traces to NFR-010)
- AIR-S03: System MUST log all prompts and responses (with timestamps and token counts) to a local log file for audit purposes, with a retention period matching the application's lifetime (traces to NFR-009)

### AI Operational Requirements

- AIR-O01: System MUST enforce a token budget of 8192 output tokens per request via the `max_tokens` parameter in Claude API calls (traces to NFR-001)
- AIR-O02: System MUST implement a circuit breaker pattern for Claude API calls: after 3 consecutive failures within 60 seconds, halt requests for 30 seconds before retrying, returning a user-friendly error message during the cooldown (traces to NFR-008)
- AIR-O03: System MUST enable Anthropic `prompt_caching` with `cache_control: {"type": "ephemeral"}` on the system prompt block to achieve up to 90% cost reduction on repeated calls with the same system prompt (traces to NFR-014, FR-031)
- AIR-O04: System MUST limit base64 image payload to a maximum of 3 images per query, each resized to max 1024px on the longest edge, to control token consumption (traces to NFR-001)

### RAG Pipeline Requirements

- AIR-R01: System MUST chunk documents into 512-token segments with 50-token overlap, splitting at sentence boundaries and preferring radiology section boundaries (FINDINGS, IMPRESSION, TECHNIQUE, HISTORY, CONCLUSION) when detected (traces to FR-007)
- AIR-R02: System MUST retrieve the top-5 text chunks and top-3 images with the highest cosine similarity scores from pgvector, with no minimum similarity threshold (all results returned, ranked by distance) (traces to FR-019, FR-020)
- AIR-R03: System MUST re-rank results using a fusion strategy that combines cosine similarity scores from vector search with ts_rank scores from full-text search (when hybrid search is enabled), using reciprocal rank fusion (RRF) to merge the two ranked lists (traces to FR-023, FR-024)

### AI Architecture Pattern

**Selected Pattern:** RAG (Retrieval-Augmented Generation) with Multimodal Extension

**Rationale:** The core use case is Q&A over personal documents with source citations — the canonical RAG pattern. The multimodal extension adds image retrieval via BiomedCLIP embeddings and Claude vision API for interpreting medical images alongside text context. This is justified by AIR-001 (RAG-based Q&A), AIR-003 (multimodal context assembly), and AIR-R01 through AIR-R03 (chunking, retrieval, re-ranking pipeline).

| Pattern | Select When | Avoid When | Applicability |
|---------|-------------|------------|---------------|
| **RAG** | Q&A over docs, dynamic knowledge, citation needed | No grounding data, exact calculations | **Selected** — core Q&A + citation use case |
| Tool Calling | API actions, data fetch, system integration | Pure content generation | Not applicable — no external API actions |
| Fine-tuning | Consistent terminology, stable domain knowledge | Rapidly changing data | Not applicable — notes change frequently |
| Hybrid | Complex workflows, RAG + actions | Simple single-pattern cases | Partial — RAG + multimodal, but no tool calling |

## Architecture and Design Decisions

- **Decision 1 - Layered Modular Architecture:** Separate the system into five distinct layers: Ingestion Pipeline, Vector Store, Retrieval Engine, Generation Layer, and API/UI Layer. Each layer has well-defined interfaces and can be tested, deployed, and evolved independently. This supports NFR-013 (maintainability) and NFR-014 (config-driven parameters).

- **Decision 2 - Per-Folder Table Partitioning:** Each registered subject folder gets its own `{folder}_text_vectors` and `{folder}_image_vectors` tables in PostgreSQL. This provides natural data isolation per subject (DR-006), enables independent ingestion without table-level locking (NFR-006), supports cross-folder search via SQL UNION queries (FR-021), and allows clean deletion of a folder's index by dropping two tables.

- **Decision 3 - Provider Abstraction (Strategy Pattern):** All LLM providers implement a common `BaseProvider` interface with `generate()` and `supports_vision()` methods. The active provider is selected at runtime via configuration. This satisfies NFR-013 and FR-032 — adding a new provider requires only one new class file with no changes to retrieval, API routing, or frontend code.

- **Decision 4 - Resume-Safe Ingestion with SQLite State Machine:** Each file transitions through states: pending → in_progress → done/error. State is tracked in SQLite (separate from pgvector) with SHA-256 file hash as identity key. On restart, files with status "done" and matching hash are skipped. This satisfies NFR-007 and DR-005 while keeping pgvector free of ingestion metadata.

- **Decision 5 - Dual-Embedding Multimodal Pipeline:** Use separate embedding models for text (BioMedBERT, 384 dimensions) and images (BiomedCLIP, 512 dimensions). Different vector dimensionalities require separate database tables. At query time, the user's question is embedded into both vector spaces for multimodal retrieval, then results are fused. This satisfies FR-008, FR-009, and AIR-003.

- **Decision 6 - Hybrid Search (Vector + Full-Text):** Combine pgvector cosine similarity with PostgreSQL tsvector/ts_rank full-text search using reciprocal rank fusion (RRF). This is critical for rare medical terms (e.g., "pneumomediastinum") that may not have close vector neighbours but match exact keywords. Satisfies FR-023 and AIR-R03.

- **Decision 7 - SSE Streaming via FastAPI StreamingResponse:** Use Server-Sent Events for real-time token delivery from FastAPI to the React frontend. React consumes via the native EventSource API. SSE is simpler than WebSockets for unidirectional streaming and sufficient for this use case. Satisfies NFR-004 and FR-030.

- **Decision 8 - Prompt Caching for Cost Optimisation:** Use Anthropic's `cache_control: {"type": "ephemeral"}` on the static radiology system prompt block. Since the system prompt is identical across all requests, caching yields up to 90% cost reduction on input tokens. Satisfies AIR-O03 and FR-031.

## Technology Stack

| Layer | Technology | Version | Justification (NFR/DR/AIR) |
|-------|------------|---------|----------------------------|
| Frontend | React 18 + Vite + Tailwind CSS v3 + shadcn/ui | React 18.3, Vite 5.x, Tailwind 3.4 | NFR-015 (real-time progress), spec constraint (JS only) |
| Frontend State | Zustand + TanStack Query v5 | Zustand 4.x, TQ 5.x | NFR-014 (maintainability), NFR-015 (reactive updates) |
| Frontend HTTP | axios + EventSource (native) | axios 1.7 | NFR-004 (SSE streaming), FR-030 |
| Mobile | N/A | - | Not applicable — desktop web application |
| Backend | FastAPI + Uvicorn | FastAPI 0.115, Uvicorn 0.32 | NFR-001 (async performance), NFR-004 (SSE streaming), FR-043 |
| Backend Validation | Pydantic v2 | 2.9 | NFR-014 (type safety), TR-010 |
| Database | PostgreSQL 16 + pgvector | PG 16, pgvector 0.7 | DR-001/DR-002 (vector storage), NFR-003 (HNSW search), NFR-005 (scale) |
| State Database | SQLite | 3.x (stdlib) | DR-003 (ingestion tracking), NFR-007 (resume safety) |
| AI/ML - LLM | Claude API (claude-haiku-4-5-20251001) via anthropic SDK | anthropic 0.39 | AIR-001 (RAG generation), AIR-O03 (prompt caching) |
| AI/ML - Text Embeddings | sentence-transformers (pritamdeka/S-PubMedBert-MS-MARCO) | sentence-transformers 3.3 | AIR-R01 (chunking), DR-001 (384d vectors), FR-053 (biomedical) |
| AI/ML - Image Embeddings | open_clip (BiomedCLIP-PubMedBERT_256-vit_base_patch16_224) | open_clip 2.28 | AIR-R02 (image retrieval), DR-002 (512d vectors), FR-053 (biomedical) |
| Document Parsing | PyMuPDF (fitz) + python-docx + pytesseract | PyMuPDF 1.24, python-docx 1.1, pytesseract 0.3 | FR-002/FR-003/FR-004/FR-005 |
| Image Processing | Pillow | 10.4 | AIR-O04 (resize to 1024px), FR-003 (PNG conversion) |
| Testing | pytest + pytest-asyncio + httpx | pytest 8.3 | NFR-014 (maintainability) |
| Infrastructure | Docker + Docker Compose | Docker 27, Compose 2.x | NFR-012 (single-command deploy), NFR-011 (network isolation) |
| Security | python-dotenv + .gitignore | python-dotenv 1.0 | NFR-009 (API key protection), NFR-010 (local data) |
| Deployment | Docker Compose (local only) | - | NFR-012, spec constraint (local deployment) |
| Monitoring | Python logging (stdlib) + structured JSON logs | - | AIR-S03 (audit logging), NFR-008 (error tracking) |
| Documentation | Markdown (README.md) | - | NFR-014 (maintainability) |

### Alternative Technology Options

- **Pinecone (vector store):** Cloud-hosted managed vector database with excellent performance and scaling. Rejected because NFR-010 requires all data to remain local — Pinecone would transmit embeddings to external servers, violating the data locality constraint.
- **Milvus (vector store):** Self-hosted vector database with strong scaling capabilities. Rejected because it requires a heavier infrastructure footprint (etcd, MinIO, standalone server) which is excessive for a single-user local study tool. pgvector runs inside the existing PostgreSQL container with zero additional services.
- **ChromaDB (vector store):** Lightweight, Python-native vector store. Considered as optional local dev fallback only. Rejected as primary store because it does not reliably handle multi-GB corpora at production scale (spec constraint) and lacks PostgreSQL's full-text search capabilities needed for hybrid retrieval.
- **Django (backend):** Full-featured Python web framework. Rejected because its ORM and middleware stack add unnecessary overhead for an API-only backend, and it lacks native async support for SSE streaming (NFR-004).
- **Flask (backend):** Lightweight Python web framework. Rejected because it lacks native async support and Pydantic-based request validation, both of which FastAPI provides out of the box for this use case.
- **OpenAI GPT-4o (LLM):** Vision-capable model with strong performance. Rejected as primary because it is more expensive than Claude claude-haiku-4-5-20251001 and does not offer equivalent prompt caching discounts (AIR-O03). Available as future provider via the abstraction layer.

### AI Component Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| Model Provider | Anthropic Claude (claude-haiku-4-5-20251001) | Primary LLM for RAG generation with vision capability |
| Vector Store | PostgreSQL 16 + pgvector (HNSW) | Embedding storage and approximate nearest-neighbour retrieval |
| AI Gateway | Custom provider abstraction (base_provider.py) | Request routing to Claude/Ollama/Gemini, config-driven switching |
| Text Embedding | BioMedBERT (S-PubMedBert-MS-MARCO) | Biomedical text embedding (384 dimensions), free, local |
| Image Embedding | BiomedCLIP (PubMedBERT_256-vit_base_patch16_224) | Medical image embedding (512 dimensions), free, local |
| Guardrails | System prompt constraints + max_tokens limit | Context-only answering, no diagnosis, citation enforcement |

### Technology Decision

| Metric (from NFR/DR/AIR) | pgvector | Pinecone | Milvus | Rationale |
|--------------------------|----------|----------|--------|-----------|
| NFR-010 Local data (weight: 5) | 10 | 0 | 8 | pgvector in Docker = fully local; Pinecone is cloud-only |
| NFR-003 Search latency (weight: 4) | 8 | 9 | 9 | All support HNSW; pgvector sufficient for single-user scale |
| NFR-005 Scale to 10GB+ (weight: 4) | 8 | 10 | 10 | pgvector handles millions of vectors; per-folder partitioning mitigates |
| DR-008 Hybrid search (weight: 5) | 10 | 3 | 5 | pgvector natively combines with PostgreSQL tsvector; others require external FTS |
| NFR-012 Single-command deploy (weight: 3) | 10 | 7 | 4 | pgvector = one Docker service; Milvus needs etcd + MinIO |
| Cost (weight: 4) | 10 | 3 | 8 | pgvector is free; Pinecone has usage-based pricing |
| **Weighted Total** | **233** | **117** | **178** | **pgvector wins decisively** |

| Metric (from NFR/AIR) | Claude Haiku | GPT-4o | Ollama Local | Rationale |
|------------------------|-------------|--------|--------------|-----------|
| AIR-001 Vision + RAG (weight: 5) | 10 | 10 | 4 | Claude & GPT-4o both support vision; Ollama limited |
| AIR-O03 Prompt caching (weight: 4) | 10 | 5 | 0 | Anthropic offers 90% cache discount; OpenAI less aggressive |
| Cost per 1M tokens (weight: 5) | 10 | 4 | 10 | Haiku is cheapest commercial; Ollama free but quality varies |
| NFR-001 Latency (weight: 3) | 8 | 8 | 6 | Cloud models faster than local inference on consumer hardware |
| AIR-Q01 Quality (weight: 3) | 8 | 9 | 5 | GPT-4o slightly higher quality; Ollama varies by model |
| **Weighted Total** | **194** | **136** | **110** | **Claude Haiku wins for cost-optimised RAG** |

## Technical Requirements

### Technology Choices

- TR-001: System MUST use React 18 with Vite as the build tool, with all frontend files in .js or .jsx format and zero TypeScript files (justified by spec constraint, NFR-014)
- TR-002: System MUST use Tailwind CSS v3 for styling with the dark mode class strategy, and shadcn/ui (JavaScript version) for UI components (justified by NFR-015)
- TR-003: System MUST use FastAPI with Uvicorn as the ASGI server for the Python backend (justified by NFR-001, NFR-004)
- TR-004: System MUST use PostgreSQL 16 with the pgvector extension (version 0.7+) as the primary vector database (justified by DR-001, DR-002, NFR-003, NFR-005)
- TR-005: System MUST use the sentence-transformers library with the "pritamdeka/S-PubMedBert-MS-MARCO" model for text embeddings, producing 384-dimensional vectors (justified by AIR-R01, DR-001, FR-053)
- TR-006: System MUST use the open_clip library with the "hf-hub:microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224" model for image embeddings, producing 512-dimensional vectors (justified by AIR-R02, DR-002, FR-053)
- TR-007: System MUST use the anthropic Python SDK to call the Claude API (claude-haiku-4-5-20251001) with vision and prompt_caching enabled (justified by AIR-001, AIR-O03)
- TR-008: System MUST use PyMuPDF (fitz) for PDF text and image extraction, python-docx for Word document parsing, and pytesseract with Tesseract OCR for scanned page text extraction (justified by FR-002, FR-003, FR-004, FR-005)
- TR-009: System MUST use SQLite (Python stdlib sqlite3) for ingestion state tracking, separate from the pgvector database (justified by DR-003, NFR-007)

### Architecture Patterns

- TR-010: System MUST use Pydantic v2 models for all FastAPI request and response schemas, ensuring runtime validation of all API inputs and outputs (justified by NFR-014)
- TR-011: System MUST implement SSE streaming using FastAPI's StreamingResponse for real-time token delivery, consumed by the React frontend via the native EventSource API (justified by NFR-004, FR-030)
- TR-012: System MUST implement the Strategy pattern for LLM providers via a BaseProvider abstract class with `generate()` and `supports_vision()` methods, with concrete implementations for Claude, Ollama, and Gemini (justified by NFR-013, FR-032)

### Platform Requirements

- TR-013: System MUST provide a docker-compose.yml defining three services: postgres (pgvector-enabled, port 5432 internal), backend (FastAPI, port 8000), and frontend (Vite dev, port 5173), with init_db.sql auto-executed on first PostgreSQL start (justified by NFR-012, FR-048, FR-049)
- TR-014: System MUST use concurrent.futures.ThreadPoolExecutor with max_workers=4 for parallel folder ingestion (justified by NFR-006, FR-010)

### Integration Requirements

- TR-015: System MUST configure FastAPI CORS middleware to allow requests from http://localhost:5173 (React dev server) with appropriate methods and headers (justified by NFR-012, FR-050)

### Development Standards

- TR-016: System MUST use python-dotenv to load environment variables from a .env file, with a .env.example file documenting required variables without real values (justified by NFR-009, FR-052)
- TR-017: System MUST use Zustand for global frontend state management (chat messages, active provider, selected folders, ingestion progress) and TanStack Query v5 for server state and API data fetching (justified by NFR-015)

## Technical Constraints & Assumptions

- **TC-1 (Constraint):** Frontend MUST use plain JavaScript (.js/.jsx) exclusively. No TypeScript (.ts/.tsx), no tsconfig.json, no @types packages. This is a hard project requirement that cannot be overridden by architecture decisions.
- **TC-2 (Constraint):** PostgreSQL + pgvector is the mandatory primary vector store. ChromaDB may only be used as an optional local development fallback, never as the production store.
- **TC-3 (Constraint):** Only biomedical-tuned embedding models (BioMedBERT for text, BiomedCLIP for images) are permitted. Generic models (all-MiniLM, text-embedding-3-small) are explicitly prohibited.
- **TC-4 (Constraint):** All data must remain local. The only permitted outbound API call is to the Anthropic API for generation. No documents, images, or embeddings may be transmitted to any other external service.
- **TC-5 (Assumption):** The host machine has at least 16GB RAM, 50GB free disk space, Docker Desktop installed, Python 3.10+, and a stable internet connection for Claude API calls.
- **TC-6 (Assumption):** Study notes have been de-identified by the user before indexing. The system does not perform automated PHI/PII detection or redaction.
- **TC-7 (Assumption):** Tesseract OCR is installed on the system or available in the Docker image for scanned page text extraction.
- **TC-8 (Constraint):** The system is designed for single-user local use. No multi-tenancy, authentication, or role-based access control is required.

## Development Workflow

1. **Environment Setup:** Clone repository, copy `.env.example` to `.env`, add Anthropic API key, run `docker-compose up` to start PostgreSQL with pgvector. Install Python backend dependencies in a virtualenv. Install frontend dependencies with `npm install`.
2. **Database Initialisation:** `init_db.sql` auto-executes on first PostgreSQL container start, creating the `vector` and `pg_trgm` extensions. Per-folder tables are created dynamically during ingestion.
3. **Backend Development:** Implement modules in order: config.py → ingest/ (folder_scanner, pdf_parser, image_extractor, chunker, embedder, state_tracker, parallel_ingestor) → store/ (pgvector_store) → retrieve/ (text_retriever, image_retriever, fusion) → providers/ (base_provider, claude_provider, ollama_provider, gemini_provider) → routers/ (folders, ingest, chat) → main.py.
4. **Frontend Development:** Implement modules in order: api/client.js → store/appStore.js → hooks/ (useFolders, useIngest, useChat) → components/ (FolderManager, IngestionDashboard, ChatPanel, MessageBubble, SourceSidebar, ImageViewer, FolderSelector, ProviderSelector, ModalityFilter) → App.jsx → main.jsx.
5. **Integration Testing:** Register a test folder with sample PDFs, run ingestion, verify vectors in pgvector, query via chat endpoint, confirm SSE streaming, validate citations in responses. Test pause/resume, provider switching, modality filtering, and cross-folder search.
