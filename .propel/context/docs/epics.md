---
post_title: "Epic Decomposition - Multimodal RAG for Radiologist Study Notes"
author1: "ShaukathAhmed"
post_slug: "radiology-rag-epics"
ai_note: "AI-assisted epic decomposition"
summary: "Epic backlog for the Radiology RAG system: 13 epics covering infrastructure, data, ingestion, retrieval, AI generation, frontend, backend API, provider switching, and privacy."
post_date: "2026-05-28"
---

## Epic Summary Table

| Epic ID | Epic Title | Mapped Requirement IDs |
|---------|------------|------------------------|
| EP-TECH | Project Foundation & Infrastructure Setup | FR-048, FR-049, FR-050, TR-013, TR-015, TR-016, NFR-012, NFR-011 |
| EP-DATA-I | Core Data Schema & Storage | DR-001, DR-002, DR-003, DR-004, DR-005, DR-006, FR-014, FR-015, FR-016, TR-004, TR-009 |
| EP-DATA-II | Data Indexing & Lifecycle | DR-007, DR-008, DR-009, DR-010, FR-017, FR-018 |
| EP-001-I | Document Parsing & Text/Image Extraction | FR-001, FR-002, FR-003, FR-004, FR-005, FR-006, FR-007, TR-008, AIR-R01 |
| EP-001-II | Embedding, State Tracking & Parallel Ingestion | FR-008, FR-009, FR-010, FR-011, FR-012, FR-013, TR-005, TR-006, TR-014, NFR-002, NFR-006, NFR-007, NFR-008 |
| EP-002 | Semantic Search & Retrieval | FR-019, FR-020, FR-021, FR-022, FR-023, FR-024, FR-025, AIR-R02, AIR-R03, NFR-003, NFR-005 |
| EP-003 | AI-Powered Answer Generation | FR-026, FR-027, FR-028, FR-029, FR-030, FR-031, AIR-001, AIR-002, AIR-003, AIR-004, AIR-005, TR-007 |
| EP-004 | AI Quality, Safety & Operational Controls | AIR-Q01, AIR-Q02, AIR-Q03, AIR-S01, AIR-S02, AIR-S03, AIR-O01, AIR-O02, AIR-O03, AIR-O04, NFR-001 |
| EP-005 | Provider Abstraction & Runtime Switching | FR-032, TR-010, TR-011, TR-012, NFR-004, NFR-013, NFR-014 |
| EP-006 | Chat Interface & Source Exploration | FR-033, FR-034, FR-035, FR-040, FR-042, TR-001, TR-002, TR-017, NFR-015, NFR-016 |
| EP-007 | Folder Management & Ingestion Monitoring UI | FR-036, FR-037, FR-038, FR-039, FR-041 |
| EP-008 | Backend API & Integration Layer | FR-043, FR-044, FR-045, FR-046, FR-047, TR-003 |
| EP-009 | Privacy & Data Security | FR-051, FR-052, FR-053, FR-054, NFR-009, NFR-010 |

## Epic Description

### EP-TECH: Project Foundation & Infrastructure Setup

**Business Value**: Enables all subsequent development by establishing the containerised development environment, project scaffolding, and deployment infrastructure.

**Description**: Bootstrap the entire project from scratch. Set up Docker Compose with three services (PostgreSQL + pgvector, FastAPI backend, React + Vite frontend). Create the init_db.sql script that auto-provisions pgvector and pg_trgm extensions. Configure CORS middleware, environment variable loading via python-dotenv, and .env.example. Bind PostgreSQL to the internal Docker network only. Verify that `docker-compose up` brings up all services within 60 seconds.

**UI Impact**: No

**Screen References**: N/A

**Key Deliverables**:

- docker-compose.yml with postgres, backend, and frontend services
- init_db.sql creating pgvector and pg_trgm extensions
- FastAPI project skeleton with CORS middleware (localhost:5173)
- React 18 + Vite project skeleton with Tailwind CSS v3
- .env.example with documented variables (ANTHROPIC_API_KEY, DATABASE_URL)
- .gitignore with .env, data/, node_modules/
- Python requirements.txt / pyproject.toml
- package.json with Vite, React, Tailwind dependencies

**Dependent EPICs**:

- None

---

### EP-DATA-I: Core Data Schema & Storage

**Business Value**: Enables data operations for all feature epics requiring persistence by establishing the vector storage schema, ingestion state tracking, and folder registry.

**Description**: Implement the pgvector_store module that dynamically creates per-folder text and image vector tables with the naming convention `{folder}_text_vectors` and `{folder}_image_vectors`. Create the SQLite schema for ingestion state tracking (ingestion_state table) and folder registry (registered_folders table). Implement upsert operations for text vectors (384d with chunk_text, source_file, page_num, section, folder_name, file_hash metadata) and image vectors (512d with image_path, source_file, page_num, folder_name metadata). Implement SHA-256 hash-based deduplication and per-folder table isolation for clean index deletion.

**UI Impact**: No

**Screen References**: N/A

**Key Deliverables**:

- pgvector_store.py with dynamic table creation and upsert operations
- state_tracker.py with SQLite schema for ingestion_state and registered_folders
- Per-folder table creation DDL (text_vectors, image_vectors)
- SHA-256 deduplication logic
- Per-folder data isolation (drop two tables to remove a folder's index)

**Dependent EPICs**:

- EP-TECH - Foundational - Requires Docker infrastructure and PostgreSQL service

---

### EP-DATA-II: Data Indexing & Lifecycle

**Business Value**: Ensures sub-second vector search and hybrid retrieval by creating the HNSW and GIN indexes, and establishes data retention rules for extracted images.

**Description**: Create HNSW indexes on all vector columns (m=16, ef_construction=64, vector_cosine_ops) for approximate nearest-neighbour search. Create GIN indexes using to_tsvector('english', chunk_text) on text vector tables for PostgreSQL full-text search. Implement image file storage at data/extracted_images/{folder_name}/ with filename derivation from source file and page number. Ensure dynamic table and index creation happens at ingestion time via DDL in pgvector_store.py, requiring no manual migration for new folders.

**UI Impact**: No

**Screen References**: N/A

**Key Deliverables**:

- HNSW index creation (m=16, ef_construction=64, vector_cosine_ops)
- GIN index creation (to_tsvector on chunk_text)
- Extracted image file storage on local disk
- Dynamic DDL for per-folder index creation at ingestion time

**Dependent EPICs**:

- EP-DATA-I - Decomposed - This is Part II of the Data Schema epic; requires core tables to exist before indexes can be created

---

### EP-001-I: Document Parsing & Text/Image Extraction

**Business Value**: Enables the system to ingest the user's study notes by parsing PDFs, Word documents, and text files, extracting both text and images with page-level metadata.

**Description**: Implement the document parsing pipeline: folder_scanner.py to recursively discover .pdf, .docx, and .txt files; pdf_parser.py using PyMuPDF for per-page text extraction; image_extractor.py for extracting embedded images from PDFs and saving as PNGs; python-docx integration for Word documents; UTF-8 text file reading with encoding error handling; Tesseract OCR for scanned pages with confidence logging. Implement the chunker that splits text into 512-token segments with 50-token overlap at sentence boundaries, preferring radiology section boundaries (FINDINGS, IMPRESSION, TECHNIQUE, HISTORY, CONCLUSION).

**UI Impact**: No

**Screen References**: N/A

**Key Deliverables**:

- folder_scanner.py with recursive file discovery (.pdf, .docx, .txt)
- pdf_parser.py with PyMuPDF per-page text and image extraction
- image_extractor.py with PNG save and OCR fallback (pytesseract)
- Word document parser using python-docx
- Plain text reader with UTF-8 encoding error handling
- chunker.py with 512-token / 50-overlap / section-boundary splitting

**Dependent EPICs**:

- EP-TECH - Foundational - Requires project scaffolding and Python environment

---

### EP-001-II: Embedding, State Tracking & Parallel Ingestion

**Business Value**: Completes the ingestion pipeline by embedding parsed content into biomedical vector spaces, tracking progress in SQLite, and running up to 4 folders in parallel with resume-safe processing.

**Description**: Implement the embedder module with BioMedBERT (384d text vectors) and BiomedCLIP (512d image vectors). Build the parallel_ingestor using ThreadPoolExecutor(max_workers=4) for concurrent folder processing. Integrate the state_tracker for per-file state machine transitions (pending → in_progress → done/error) with SHA-256 hash-based resume. Track ingestion progress (percentage, files done, ETA, error count). Ensure file-level error isolation so a single corrupt file does not halt the remaining folder. Enforce the 16GB peak memory constraint during parallel ingestion of a 300MB+ folder.

**UI Impact**: No

**Screen References**: N/A

**Key Deliverables**:

- embedder.py with BioMedBERT text embedding (384d) and BiomedCLIP image embedding (512d)
- parallel_ingestor.py with ThreadPoolExecutor(max_workers=4)
- State machine integration (pending → in_progress → done/error)
- SHA-256 hash-based resume-safe ingestion
- Per-file error isolation (skip failed files, continue processing)
- Progress reporting (percentage, files done, ETA, errors)

**Dependent EPICs**:

- EP-001-I - Decomposed - This is Part II of the Document Ingestion epic; requires parsed text chunks and extracted images from Part I

---

### EP-002: Semantic Search & Retrieval

**Business Value**: Delivers the core search capability — users ask questions and the system finds the most relevant text chunks and medical images from their notes using semantic, keyword, and hybrid search.

**Description**: Implement text_retriever.py for top-5 cosine similarity search against per-folder pgvector text tables. Implement image_retriever.py for top-3 cosine similarity search against image tables. Build cross-folder search via UNION queries across all selected folder tables. Build single-folder search against individual tables. Implement hybrid search combining pgvector cosine scores with PostgreSQL ts_rank full-text scores. Implement fusion.py with reciprocal rank fusion (RRF) to merge vector and FTS ranked lists, remove duplicate sources, and re-rank by combined relevance. Support modality filtering (text only, images only, both). Ensure search executes within 500ms against 500K vectors using HNSW.

**UI Impact**: No

**Screen References**: N/A

**Key Deliverables**:

- text_retriever.py with top-5 cosine similarity search
- image_retriever.py with top-3 cosine similarity search
- Cross-folder UNION search
- Per-folder isolated search
- Hybrid search (vector + full-text ts_rank)
- fusion.py with reciprocal rank fusion (RRF)
- Modality filtering (text/images/both)

**Dependent EPICs**:

- EP-DATA-II - Foundational - Requires pgvector tables with HNSW and GIN indexes for search

---

### EP-003: AI-Powered Answer Generation

**Business Value**: Delivers the primary user value — streaming, cited, multimodal answers generated from the user's own study notes via Claude vision API with RAG.

**Description**: Implement the Claude provider using the anthropic SDK to call claude-haiku-4-5-20251001 with vision enabled. Assemble RAG prompts with: system context (radiology study assistant), retrieved text chunks with source metadata, and up to 3 base64-encoded images (resized to max 1024px). Instruct Claude to cite folder name, source filename, and page number for every claim. Maintain conversation memory of the last 5 user-assistant exchanges per session. Stream responses via SSE using FastAPI StreamingResponse. Enable prompt_caching with cache_control: {"type": "ephemeral"} on the system prompt for 90% cost reduction. Implement text-only fallback when no images are found or provider lacks vision support.

**UI Impact**: No

**Screen References**: N/A

**Key Deliverables**:

- claude_provider.py implementing BaseProvider interface
- Prompt assembly with system context, text chunks, and base64 images
- Citation instruction in system prompt
- Conversation memory (last 5 exchanges)
- SSE streaming via FastAPI StreamingResponse
- Prompt caching (cache_control: ephemeral)
- Text-only fallback for non-vision providers

**Dependent EPICs**:

- EP-DATA-II - Foundational - Requires data layer for context retrieval and storage

---

### EP-004: AI Quality, Safety & Operational Controls

**Business Value**: Ensures the AI assistant answers safely, accurately, and cost-efficiently — preventing hallucination, blocking clinical diagnoses, enforcing citations, and managing API costs.

**Description**: Implement system prompt guardrails: context-only answering (no external knowledge), no clinical diagnoses or treatment recommendations, mandatory citation for every factual claim. Enforce the 8192 max_tokens output limit. Implement a circuit breaker for Claude API calls (3 consecutive failures within 60 seconds → 30-second cooldown with user-friendly error). Enable prompt caching for cost optimisation. Limit image payload to 3 images per query at max 1024px. Implement audit logging (prompts, responses, timestamps, token counts) to a local log file. Target p95 latency under 5 seconds for complete AI response generation. Maintain hallucination rate below 5% via system prompt enforcement.

**UI Impact**: No

**Screen References**: N/A

**Key Deliverables**:

- System prompt with context-only, no-diagnosis, citation-enforcement instructions
- max_tokens: 8192 enforcement
- Circuit breaker (3 failures / 60s → 30s cooldown)
- Image payload limit (3 images, max 1024px)
- Audit logging (prompts, responses, timestamps, token counts)
- Hallucination rate monitoring via system prompt constraints
- p95 latency target (< 5s for complete generation)

**Dependent EPICs**:

- None

---

### EP-005: Provider Abstraction & Runtime Switching

**Business Value**: Allows users to switch between AI providers (Claude, Ollama, Gemini) at runtime without re-indexing, reducing vendor lock-in and enabling offline usage via Ollama.

**Description**: Implement the BaseProvider abstract class with generate() and supports_vision() methods. Create concrete provider implementations for Claude, Ollama, and Gemini. Implement runtime provider selection via configuration. Use Pydantic v2 models for all API request/response schemas. Stream responses via SSE using FastAPI StreamingResponse with EventSource on the frontend. Externalise all tunable parameters (chunk size, overlap, top_k, model name, max images, HNSW params) into config.py. Ensure adding a new provider requires only a single new class file with no changes to retrieval, API routing, or frontend code.

**UI Impact**: No

**Screen References**: N/A

**Key Deliverables**:

- base_provider.py with BaseProvider abstract class
- ollama_provider.py implementing BaseProvider
- gemini_provider.py implementing BaseProvider
- Pydantic v2 request/response schemas
- SSE streaming integration with EventSource
- config.py with all externalised parameters
- Provider registration and runtime selection logic

**Dependent EPICs**:

- EP-TECH - Foundational - Requires backend project structure

---

### EP-006: Chat Interface & Source Exploration

**Business Value**: Delivers the primary user-facing experience — a chat interface with streaming markdown answers, citation badges, source sidebar with exact text chunks and image thumbnails, and a fullscreen image lightbox.

**Description**: Build the React 18 frontend chat experience using plain JavaScript (.js/.jsx), Tailwind CSS v3, and shadcn/ui components. Implement ChatPanel with streaming message bubbles (markdown + citation badges). Build SourceSidebar showing cited text chunks with metadata (folder, file, page, section) and image thumbnails. Implement ImageViewer with fullscreen lightbox (open on thumbnail click). Add ModalityFilter control (text only, images only, both). Display a persistent, non-dismissible disclaimer banner. Use Zustand for global state and TanStack Query v5 for server state. Ensure ingestion progress updates render at least every 2 seconds.

**UI Impact**: Yes

**Screen References**: N/A

**Key Deliverables**:

- ChatPanel.jsx with streaming message bubbles and markdown rendering
- MessageBubble.jsx with citation badges
- SourceSidebar.jsx with cited text chunks and image thumbnails
- ImageViewer.jsx with fullscreen lightbox
- ModalityFilter.jsx (text/images/both selection)
- Disclaimer banner component
- appStore.js (Zustand) and client.js (axios + EventSource)
- Dark/light mode support via Tailwind dark class

**Dependent EPICs**:

- EP-TECH - Foundational - Requires React + Vite project scaffolding

---

### EP-007: Folder Management & Ingestion Monitoring UI

**Business Value**: Enables users to manage their study note folders and monitor ingestion progress with live feedback, pause/resume controls, and error logs.

**Description**: Build the FolderManager view listing all registered folders with size, file count, and ingestion status. Implement FolderSelector with checkboxes for query scoping. Build IngestionDashboard with per-folder live progress bars, ETA display, pause/resume buttons, and an error log modal. Implement ProviderSelector dropdown for runtime AI provider switching. Add dark/light mode toggle using Tailwind CSS dark mode class strategy. All components in plain JavaScript (.js/.jsx).

**UI Impact**: Yes

**Screen References**: N/A

**Key Deliverables**:

- FolderManager.jsx with folder listing and metadata display
- FolderSelector.jsx with multi-select checkboxes
- IngestionDashboard.jsx with progress bars, ETA, pause/resume, error log
- ProviderSelector.jsx dropdown
- Dark/light mode toggle

**Dependent EPICs**:

- EP-TECH - Foundational - Requires React + Vite project scaffolding

---

### EP-008: Backend API & Integration Layer

**Business Value**: Exposes all backend capabilities as a well-defined REST API, enabling the React frontend to communicate with ingestion, retrieval, and generation services.

**Description**: Implement FastAPI routers for all API endpoints. POST /chat accepts user message, selected folders, modality filter, and provider, returning an SSE stream. POST /ingest/folder accepts a folder path and starts background ingestion. GET /ingest/status returns per-folder progress. GET /folders returns all registered folders with metadata. POST /folders/register validates and registers a new folder. Use FastAPI with Uvicorn as the ASGI server. All endpoints use Pydantic v2 for request validation.

**UI Impact**: No

**Screen References**: N/A

**Key Deliverables**:

- routers/chat.py with POST /chat (SSE streaming)
- routers/ingest.py with POST /ingest/folder and GET /ingest/status
- routers/folders.py with GET /folders and POST /folders/register
- main.py with FastAPI app, router registration, and CORS
- Pydantic v2 request/response models

**Dependent EPICs**:

- EP-TECH - Foundational - Requires FastAPI project structure and Docker infrastructure

---

### EP-009: Privacy & Data Security

**Business Value**: Ensures the user's medical study data remains secure and local, with proper API key management and biomedical-only embedding models.

**Description**: Enforce local-only storage for all documents, extracted images, and vector data. Ensure the Anthropic API key is loaded exclusively from .env via python-dotenv, never logged, displayed, or included in API responses. Mandate biomedical-tuned embedding models only (BioMedBERT, BiomedCLIP) — no generic models permitted. Preserve radiology terminology exactly during chunking (no paraphrasing). Bind PostgreSQL to localhost within Docker network only. Ensure no data is transmitted externally except to the Anthropic API for generation.

**UI Impact**: No

**Screen References**: N/A

**Key Deliverables**:

- .env-only API key loading with python-dotenv
- .gitignore with .env exclusion
- Local-only storage enforcement (documents, images, vectors)
- Biomedical model validation (reject generic models)
- Terminology preservation in chunker
- PostgreSQL network isolation (internal Docker only)

**Dependent EPICs**:

- EP-TECH - Foundational - Requires infrastructure and environment setup
