---
post_title: "Multimodal RAG System for Radiologist Study Notes"
author1: "ShaukathAhmed"
post_slug: "radiology-rag-spec"
ai_note: "AI-assisted requirements specification"
summary: "Production-ready multimodal RAG system enabling radiologist students to search GB-scale study notes (text + medical images) using Claude vision API, pgvector, BioMedBERT, and BiomedCLIP."
post_date: "2026-05-28"
---

## Feature Goal

Build a production-ready **Multimodal Retrieval-Augmented Generation (RAG)** system that enables radiology students and residents to semantically search, retrieve, and query their personal study notes at GB scale. The system ingests multiple folders of PDFs (with embedded X-rays, CT scans, MRI slices), Word documents, and plain text files. It extracts both text and images, embeds them with biomedical-tuned models (BioMedBERT for text, BiomedCLIP for images), stores vectors in PostgreSQL with pgvector for scalable ANN search, and generates cited answers via the Claude vision API with SSE streaming. The React 18 frontend (plain JavaScript, no TypeScript) provides chat, source inspection, image viewing, folder management, and ingestion monitoring.

**Current State:** No system exists. Study notes are scattered across local folders with no search capability beyond OS-level filename search.

**Desired End State:** A fully containerised (Docker) local system where the user registers note folders, ingests them in parallel, and asks natural language questions that return cited, multimodal answers grounded in their own notes.

## Business Justification

- **Accelerated study workflow:** Replaces manual file browsing with instant semantic search across all subjects, reducing time-to-answer from minutes to seconds
- **Multimodal understanding:** Surfaces relevant radiology images alongside text findings, enabling visual study reinforcement that simple text search cannot provide
- **Multi-subject organisation:** Per-folder indexing and cross-folder search lets the user manage distinct rotations (Chest, Neuro, MSK, Abdomen) while querying holistically
- **Data privacy:** All data remains local (pgvector in Docker); only the Anthropic API receives query context for generation, satisfying personal-use data sensitivity
- **Cost efficiency:** Uses free, locally-run biomedical embedding models and the cheapest Claude model (claude-haiku-4-5-20251001) with prompt caching for 90% cost reduction on repeated calls
- **Scalability:** pgvector with HNSW indexing handles millions of vectors; per-folder table partitioning supports multi-GB corpora without performance degradation

## Feature Scope

### User-Visible Behaviour

- Register local note folders via the React UI
- Monitor per-folder ingestion progress with live progress bars, ETAs, and error logs
- Pause and resume ingestion per folder
- Ask natural language questions in a chat interface and receive streaming, cited answers
- View exact source text chunks and image thumbnails that informed each answer
- Open cited images in a fullscreen lightbox
- Filter search by modality (text only, images only, or both)
- Select which folders to search (all or specific subset)
- Switch AI provider (Claude, Ollama, Gemini) at runtime
- Toggle dark/light mode

### Technical Requirements

- React 18 frontend — plain JavaScript only (.js/.jsx), zero TypeScript
- FastAPI Python backend with SSE streaming
- PostgreSQL 16 + pgvector extension as primary vector store
- Docker Compose orchestration (postgres, backend, frontend services)
- BioMedBERT (pritamdeka/S-PubMedBert-MS-MARCO) for text embeddings
- BiomedCLIP (microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224) for image embeddings
- Claude API (claude-haiku-4-5-20251001) with vision and prompt caching
- SQLite for ingestion state tracking
- ThreadPoolExecutor for parallel multi-folder ingestion

### Success Criteria

- [ ] System ingests a 300MB+ folder of mixed PDFs, Word docs, and text files without errors
- [ ] Interrupted ingestion resumes from the last completed file (verified by file hash)
- [ ] Four folders ingest simultaneously via parallel threads
- [ ] Top-5 text chunks and top-3 images retrieved are relevant to the user query (manual spot-check)
- [ ] Every generated answer cites folder name, source filename, and page number
- [ ] SSE streaming delivers tokens to the React UI in real time (< 200ms first-token latency after API response starts)
- [ ] Cross-folder UNION search returns results from all indexed folders ranked by relevance
- [ ] Hybrid search (vector + full-text) retrieves results for rare medical terms that pure vector search misses
- [ ] All frontend files are .js or .jsx — zero .ts or .tsx files present
- [ ] Docker Compose brings up all three services (postgres, backend, frontend) with a single command
- [ ] No PHI/PII is transmitted except to the Anthropic API; all storage is local

## Functional Requirements

### Ingestion Module

- FR-001: [DETERMINISTIC] System MUST recursively scan a registered folder and discover all files with extensions `.pdf`, `.docx`, and `.txt`
- FR-002: [DETERMINISTIC] System MUST extract text from each PDF page individually using PyMuPDF, preserving page number metadata
- FR-003: [DETERMINISTIC] System MUST extract all embedded images from each PDF page using PyMuPDF and save them as PNG files to `data/extracted_images/{folder_name}/`
- FR-004: [HYBRID] System MUST detect pages with no selectable text and run Tesseract OCR to extract text, logging OCR confidence scores
- FR-005: [DETERMINISTIC] System MUST parse Word documents using python-docx, extracting paragraph text with positional metadata
- FR-006: [DETERMINISTIC] System MUST read plain text files with UTF-8 encoding, handling encoding errors gracefully
- FR-007: [DETERMINISTIC] System MUST chunk extracted text into segments of 512 tokens with 50-token overlap, splitting at sentence boundaries and preferring radiology section boundaries (FINDINGS, IMPRESSION, TECHNIQUE, HISTORY, CONCLUSION) when detected
- FR-008: [HYBRID] System MUST embed each text chunk using the BioMedBERT model (pritamdeka/S-PubMedBert-MS-MARCO), producing 384-dimensional vectors
- FR-009: [HYBRID] System MUST embed each extracted image using BiomedCLIP (microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224), producing 512-dimensional vectors
- FR-010: [DETERMINISTIC] System MUST support parallel ingestion of up to 4 folders simultaneously using ThreadPoolExecutor(max_workers=4)
- FR-011: [DETERMINISTIC] System MUST track ingestion state in a SQLite database with fields: folder_name, file_path, file_hash (SHA-256), status (pending/in_progress/done/error), chunks_done, total_chunks, started_at, completed_at
- FR-012: [DETERMINISTIC] System MUST skip files where status is "done" and the file hash matches the previously recorded hash, enabling resume-safe and incremental ingestion
- FR-013: [DETERMINISTIC] System MUST report per-folder ingestion progress including: percentage complete, files processed vs total, estimated time remaining, and error count

### Storage Module

- FR-014: [DETERMINISTIC] System MUST dynamically create per-folder pgvector tables at ingestion time using the naming convention `{folder_name}_text_vectors` and `{folder_name}_image_vectors`
- FR-015: [DETERMINISTIC] System MUST upsert text vector records with metadata: embedding (vector(384)), chunk_text, source_file, page_num, section, folder_name, file_hash, created_at
- FR-016: [DETERMINISTIC] System MUST upsert image vector records with metadata: embedding (vector(512)), image_path, source_file, page_num, folder_name, created_at
- FR-017: [DETERMINISTIC] System MUST create HNSW indexes on all vector columns with parameters m=16, ef_construction=64 using vector_cosine_ops
- FR-018: [DETERMINISTIC] System MUST create GIN indexes on chunk_text columns using to_tsvector('english', chunk_text) for PostgreSQL full-text search

### Retrieval Module

- FR-019: [HYBRID] System MUST perform semantic text search against selected folder tables, returning the top-5 most similar text chunks ranked by cosine distance
- FR-020: [HYBRID] System MUST perform semantic image search against selected folder tables, returning the top-3 most similar images ranked by cosine distance
- FR-021: [DETERMINISTIC] System MUST support cross-folder search by executing UNION queries across all folder tables, ranking results by distance
- FR-022: [DETERMINISTIC] System MUST support per-folder search by querying only the selected folder's tables
- FR-023: [HYBRID] System MUST support hybrid search combining pgvector cosine similarity scores with PostgreSQL full-text search (ts_rank) for improved precision on rare medical terms
- FR-024: [DETERMINISTIC] System MUST fuse text and image retrieval results, remove duplicate sources, and re-rank by combined relevance score
- FR-025: [DETERMINISTIC] System MUST support modality filtering allowing the user to search "text only", "images only", or "both"

### Generation Module

- FR-026: [AI-CANDIDATE] System MUST send retrieved text chunks and up to 3 base64-encoded images to the Claude API (claude-haiku-4-5-20251001) with vision enabled for answer generation
- FR-027: [DETERMINISTIC] System MUST assemble the Claude prompt with: system context (radiology study assistant instructions), retrieved text chunks with source metadata, and retrieved images as base64 content blocks
- FR-028: [AI-CANDIDATE] System MUST instruct Claude to cite the folder name, source filename, and page number for every claim in its response, using the format "Based on your notes [folder_name/filename, page X]:"
- FR-029: [AI-CANDIDATE] System MUST maintain conversation memory of the last 5 user-assistant exchanges per session and include them in subsequent Claude API calls for follow-up question support
- FR-030: [DETERMINISTIC] System MUST stream Claude API responses via Server-Sent Events (SSE) from the FastAPI backend to the React frontend using StreamingResponse
- FR-031: [DETERMINISTIC] System MUST enable prompt_caching on the system prompt to achieve up to 90% cost reduction on repeated API calls
- FR-032: [DETERMINISTIC] System MUST support runtime switching between AI providers (Claude, Ollama, Gemini) via a provider abstraction layer with a common interface

### Frontend Module

- FR-033: [DETERMINISTIC] System MUST render a chat panel that displays streaming message bubbles with markdown formatting and citation badges
- FR-034: [DETERMINISTIC] System MUST render a source sidebar showing the exact text chunks and image thumbnails that informed each answer
- FR-035: [DETERMINISTIC] System MUST provide a fullscreen image lightbox that opens when a user clicks any cited image thumbnail
- FR-036: [DETERMINISTIC] System MUST provide a folder manager view listing all registered folders with their size, indexed file count, and ingestion status
- FR-037: [DETERMINISTIC] System MUST provide a folder selector with checkboxes allowing the user to choose which folders to include in search queries
- FR-038: [DETERMINISTIC] System MUST provide an ingestion dashboard showing per-folder live progress bars, ETA, pause/resume buttons, and an error log
- FR-039: [DETERMINISTIC] System MUST provide a provider selector dropdown to switch between Claude, Ollama, and Gemini at runtime
- FR-040: [DETERMINISTIC] System MUST provide a modality filter control allowing selection of "text only", "images only", or "both"
- FR-041: [DETERMINISTIC] System MUST provide a dark/light mode toggle using Tailwind CSS dark mode class strategy
- FR-042: [DETERMINISTIC] System MUST display a persistent disclaimer banner: "For personal study only. Not a clinical diagnostic tool."

### Backend API Module

- FR-043: [DETERMINISTIC] System MUST expose a POST /chat endpoint that accepts a user message, selected folders, modality filter, and provider; returns an SSE stream of generated tokens
- FR-044: [DETERMINISTIC] System MUST expose a POST /ingest/folder endpoint that accepts a folder path and initiates background ingestion, returning a job ID
- FR-045: [DETERMINISTIC] System MUST expose a GET /ingest/status endpoint that returns per-folder ingestion progress (percentage, files done, ETA, errors)
- FR-046: [DETERMINISTIC] System MUST expose a GET /folders endpoint that returns all registered folders with metadata (name, path, size, file count, index status)
- FR-047: [DETERMINISTIC] System MUST expose a POST /folders/register endpoint that accepts a folder path, validates it exists, and registers it for ingestion

### Infrastructure Module

- FR-048: [DETERMINISTIC] System MUST provide a docker-compose.yml defining three services: postgres (postgres:16 with pgvector, port 5432), backend (FastAPI, port 8000, depends_on postgres), and frontend (Vite dev server, port 5173)
- FR-049: [DETERMINISTIC] System MUST provide an init_db.sql script that creates the pgvector and pg_trgm extensions, auto-executed on first PostgreSQL container start
- FR-050: [DETERMINISTIC] System MUST configure CORS on the FastAPI backend to allow requests from the React development server (localhost:5173)

### Privacy and Compliance Module

- FR-051: [DETERMINISTIC] System MUST store all extracted images locally in `data/extracted_images/{folder_name}/` and never upload them to external services
- FR-052: [DETERMINISTIC] System MUST store the Anthropic API key exclusively in a .env file that is listed in .gitignore
- FR-053: [DETERMINISTIC] System MUST use only biomedical-tuned embedding models (BioMedBERT, BiomedCLIP) and never substitute generic embedding models
- FR-054: [DETERMINISTIC] System MUST preserve radiology terminology exactly in chunks, never paraphrasing medical terms during the chunking process

## Use Case Analysis

### Actors and System Boundary

- **Radiology Student (Primary Actor):** End user who registers note folders, triggers ingestion, asks questions, inspects sources, and manages search scope
- **System Administrator (Secondary Actor):** Person who deploys and configures the Docker environment, manages .env settings
- **Claude API (System Actor):** External Anthropic API that receives context and generates natural language answers with vision capability
- **PostgreSQL/pgvector (System Actor):** Local database that stores and searches vector embeddings
- **BioMedBERT Model (System Actor):** Local ML model that produces text embeddings
- **BiomedCLIP Model (System Actor):** Local ML model that produces image embeddings

### Use Case Specifications

#### UC-001: Register and Ingest Note Folder

- **Actor(s):** Radiology Student
- **Goal:** Add a new folder of study notes to the system and index all its contents for search
- **Preconditions:** Docker services are running; the folder exists on the local filesystem and contains supported file types
- **Success Scenario:**
  1. Student opens the Folder Manager in the React UI
  2. Student clicks "Add Folder" and provides the local folder path
  3. System validates the folder exists and registers it via POST /folders/register
  4. System scans the folder recursively to discover all PDF, DOCX, and TXT files
  5. System creates per-folder pgvector tables ({folder_name}_text_vectors, {folder_name}_image_vectors)
  6. System begins parallel ingestion: extracts text and images, runs OCR on scanned pages, chunks text, embeds text and images
  7. System upserts all vectors into pgvector with full metadata
  8. System updates SQLite state tracker as each file completes
  9. Ingestion Dashboard displays live progress (percentage, ETA, file counts)
  10. On completion, Folder Manager shows the folder as "Indexed" with file count and vector count
- **Extensions/Alternatives:**
  - 3a. Folder path does not exist → system returns validation error, prompts user to correct
  - 6a. A PDF is corrupt → system logs the error, skips the file, continues with remaining files
  - 6b. An image cannot be embedded → system logs the error, skips the image, continues
  - 6c. Ingestion is interrupted (crash/stop) → on restart, system resumes from last completed file (matched by hash)
  - 7a. Duplicate file detected (same hash) → system skips upsert, marks as "done"
- **Postconditions:** Folder is registered and fully indexed in pgvector; all files tracked in SQLite with status "done" or "error"

##### Use Case Diagram

```plantuml
@startuml UC-001 Register and Ingest Note Folder
left to right direction
skinparam actorStyle awesome

actor "Radiology Student" as student
rectangle "Radiology RAG System" {
  usecase "Register Folder" as UC1_1
  usecase "Scan Files" as UC1_2
  usecase "Extract Text & Images" as UC1_3
  usecase "Run OCR" as UC1_4
  usecase "Chunk Text" as UC1_5
  usecase "Embed Text (BioMedBERT)" as UC1_6
  usecase "Embed Images (BiomedCLIP)" as UC1_7
  usecase "Store in pgvector" as UC1_8
  usecase "Track State (SQLite)" as UC1_9
  usecase "Show Progress" as UC1_10
}

student --> UC1_1
UC1_1 --> UC1_2 : triggers
UC1_2 --> UC1_3 : for each file
UC1_3 --> UC1_4 : if scanned page
UC1_3 --> UC1_5 : text output
UC1_5 --> UC1_6 : chunks
UC1_3 --> UC1_7 : images
UC1_6 --> UC1_8
UC1_7 --> UC1_8
UC1_8 --> UC1_9 : update status
UC1_9 --> UC1_10 : progress data
student <-- UC1_10
@enduml
```

#### UC-002: Ask Text-Based Question

- **Actor(s):** Radiology Student
- **Goal:** Ask a natural language question and receive a cited, text-grounded answer from study notes
- **Preconditions:** At least one folder is indexed; Claude API key is configured in .env
- **Success Scenario:**
  1. Student types a question in the Chat Panel (e.g., "What are the findings for right lower lobe consolidation?")
  2. Student selects target folders via Folder Selector (or leaves "All" selected)
  3. Student sets modality filter to "text only" or "both"
  4. System embeds the question using BioMedBERT
  5. System performs semantic text search across selected folder tables (top-5 chunks)
  6. If hybrid search is enabled, system also performs full-text search and fuses scores
  7. System assembles Claude prompt: system context + retrieved chunks with metadata
  8. System sends prompt to Claude API via POST /chat
  9. Claude streams response tokens via SSE
  10. Chat Panel renders streaming markdown with citation badges (e.g., "[chest_notes/Chest_CT.pdf, p.4]")
  11. Source Sidebar displays the exact text chunks that were sent to Claude
- **Extensions/Alternatives:**
  - 4a. Claude API key missing → system returns error message prompting user to configure .env
  - 5a. No relevant chunks found (all distances above threshold) → system informs user "No relevant content found in selected folders"
  - 9a. Claude API rate limit hit → system returns error with retry-after guidance
  - 10a. User asks follow-up → system includes last 5 exchanges in conversation memory
- **Postconditions:** Answer displayed in chat with citations; source chunks visible in sidebar; conversation history updated

##### Use Case Diagram

```plantuml
@startuml UC-002 Ask Text-Based Question
left to right direction
skinparam actorStyle awesome

actor "Radiology Student" as student
actor "Claude API" as claude

rectangle "Radiology RAG System" {
  usecase "Submit Question" as UC2_1
  usecase "Embed Question\n(BioMedBERT)" as UC2_2
  usecase "Text Semantic Search\n(pgvector top-5)" as UC2_3
  usecase "Full-Text Search\n(tsvector)" as UC2_4
  usecase "Fuse & Re-rank" as UC2_5
  usecase "Assemble Prompt" as UC2_6
  usecase "Stream Answer (SSE)" as UC2_7
  usecase "Display Citations" as UC2_8
}

student --> UC2_1
UC2_1 --> UC2_2
UC2_2 --> UC2_3
UC2_2 --> UC2_4 : hybrid mode
UC2_3 --> UC2_5
UC2_4 --> UC2_5
UC2_5 --> UC2_6
UC2_6 --> claude : API call
claude --> UC2_7 : stream tokens
UC2_7 --> UC2_8
student <-- UC2_8
@enduml
```

#### UC-003: Ask Image-Based Question

- **Actor(s):** Radiology Student
- **Goal:** Query study notes for relevant medical images and receive a visual + textual answer
- **Preconditions:** At least one folder with extracted images is indexed; Claude API key is configured
- **Success Scenario:**
  1. Student types an image-related question (e.g., "Show me examples of pleural effusion from my chest notes")
  2. Student sets modality filter to "images only" or "both"
  3. System embeds the question using both BioMedBERT (text) and BiomedCLIP (image query)
  4. System searches image vector tables for top-3 most similar images
  5. If modality is "both", system also retrieves top-5 text chunks
  6. System fuses and re-ranks combined results
  7. System reads top-3 image files from disk, encodes as base64
  8. System assembles Claude vision prompt: system context + text chunks + base64 images
  9. Claude generates answer referencing the images with citations
  10. Chat Panel shows Claude's answer; Source Sidebar shows image thumbnails and text chunks
  11. Student clicks an image thumbnail to open it in the fullscreen lightbox
- **Extensions/Alternatives:**
  - 4a. No relevant images found → system returns text-only answer with note "No matching images found"
  - 7a. Image file missing from disk → system logs error, excludes from prompt, continues
  - 7b. Image too large for base64 → system resizes to max 1024px before encoding
- **Postconditions:** Multimodal answer displayed; images viewable in sidebar and lightbox

##### Use Case Diagram

```plantuml
@startuml UC-003 Ask Image-Based Question
left to right direction
skinparam actorStyle awesome

actor "Radiology Student" as student
actor "Claude API" as claude

rectangle "Radiology RAG System" {
  usecase "Submit Image Query" as UC3_1
  usecase "Embed Query\n(BioMedBERT + BiomedCLIP)" as UC3_2
  usecase "Image Search\n(pgvector top-3)" as UC3_3
  usecase "Text Search\n(pgvector top-5)" as UC3_4
  usecase "Fuse Results" as UC3_5
  usecase "Encode Images\n(base64)" as UC3_6
  usecase "Vision Prompt\nto Claude" as UC3_7
  usecase "Display Answer\n+ Image Viewer" as UC3_8
}

student --> UC3_1
UC3_1 --> UC3_2
UC3_2 --> UC3_3
UC3_2 --> UC3_4 : if modality=both
UC3_3 --> UC3_5
UC3_4 --> UC3_5
UC3_5 --> UC3_6 : top-3 images
UC3_6 --> UC3_7
UC3_7 --> claude
claude --> UC3_8
student <-- UC3_8
@enduml
```

#### UC-004: Cross-Folder Comparative Search

- **Actor(s):** Radiology Student
- **Goal:** Compare findings across multiple subject folders in a single query
- **Preconditions:** Two or more folders are indexed
- **Success Scenario:**
  1. Student selects multiple folders in the Folder Selector (e.g., Chest + Neuro)
  2. Student types a comparative question (e.g., "Compare CT findings for consolidation across my chest and neuro notes")
  3. System embeds the question
  4. System executes UNION queries across the selected folders' text and image tables
  5. System ranks combined results by cosine distance, preserving folder provenance
  6. System assembles prompt with clearly labelled folder sources
  7. Claude generates a comparative answer citing each folder separately
  8. Source Sidebar groups cited chunks by folder
- **Extensions/Alternatives:**
  - 4a. One selected folder has no relevant results → Claude's answer notes the absence
  - 5a. Result count exceeds context window → system truncates lowest-ranked results
- **Postconditions:** Comparative answer displayed with per-folder citations

##### Use Case Diagram

```plantuml
@startuml UC-004 Cross-Folder Comparative Search
left to right direction
skinparam actorStyle awesome

actor "Radiology Student" as student
actor "Claude API" as claude

rectangle "Radiology RAG System" {
  usecase "Select Multiple Folders" as UC4_1
  usecase "Submit Comparative Query" as UC4_2
  usecase "UNION Search\nAcross Folders" as UC4_3
  usecase "Rank & Fuse" as UC4_4
  usecase "Generate Comparative\nAnswer" as UC4_5
}

student --> UC4_1
student --> UC4_2
UC4_1 --> UC4_3
UC4_2 --> UC4_3
UC4_3 --> UC4_4
UC4_4 --> UC4_5
UC4_5 --> claude
claude --> student : cited answer per folder
@enduml
```

#### UC-005: Monitor Ingestion Progress

- **Actor(s):** Radiology Student
- **Goal:** View real-time ingestion status and control running ingestion jobs
- **Preconditions:** At least one ingestion job is running or has completed
- **Success Scenario:**
  1. Student opens the Ingestion Dashboard
  2. Dashboard displays per-folder cards with: folder name, progress bar (%), files done / total, ETA, error count
  3. Student clicks "Pause" on a folder → ingestion thread pauses after completing current file
  4. Student clicks "Resume" on a paused folder → ingestion thread resumes
  5. Student clicks "Error Log" → modal shows list of failed files with error messages
  6. On completion, progress bar shows 100% and status changes to "Done"
- **Extensions/Alternatives:**
  - 2a. No ingestion jobs exist → dashboard shows empty state with prompt to register a folder
  - 3a. Pause fails (thread already finishing) → system shows "Completing current file, will pause after"
- **Postconditions:** Student has full visibility into ingestion status; can pause/resume jobs

##### Use Case Diagram

```plantuml
@startuml UC-005 Monitor Ingestion Progress
left to right direction
skinparam actorStyle awesome

actor "Radiology Student" as student

rectangle "Radiology RAG System" {
  usecase "View Dashboard" as UC5_1
  usecase "Pause Ingestion" as UC5_2
  usecase "Resume Ingestion" as UC5_3
  usecase "View Error Log" as UC5_4
  usecase "Poll Status\n(GET /ingest/status)" as UC5_5
}

student --> UC5_1
student --> UC5_2
student --> UC5_3
student --> UC5_4
UC5_1 --> UC5_5
UC5_2 --> UC5_5
UC5_3 --> UC5_5
@enduml
```

#### UC-006: View Source Citations and Images

- **Actor(s):** Radiology Student
- **Goal:** Inspect the exact source material that informed Claude's answer
- **Preconditions:** A question has been answered with citations
- **Success Scenario:**
  1. Student reads Claude's answer in the Chat Panel, which contains citation badges (e.g., "[chest_notes/Chest_CT.pdf, p.4]")
  2. Student looks at the Source Sidebar which displays the matching text chunks and image thumbnails
  3. Student clicks a citation badge → sidebar scrolls to and highlights the corresponding chunk
  4. Student clicks an image thumbnail → fullscreen lightbox opens showing the image at full resolution
  5. Student closes the lightbox and continues the conversation
- **Extensions/Alternatives:**
  - 2a. Source image file has been deleted from disk → sidebar shows placeholder with "Image not found" message
  - 4a. Image is very large → lightbox displays with zoom/pan controls
- **Postconditions:** Student has verified the source material behind the answer

##### Use Case Diagram

```plantuml
@startuml UC-006 View Source Citations
left to right direction
skinparam actorStyle awesome

actor "Radiology Student" as student

rectangle "Radiology RAG System" {
  usecase "Read Cited Answer" as UC6_1
  usecase "View Source Chunks\nin Sidebar" as UC6_2
  usecase "Click Citation Badge" as UC6_3
  usecase "Open Image Lightbox" as UC6_4
}

student --> UC6_1
UC6_1 --> UC6_2
student --> UC6_3
UC6_3 --> UC6_2 : scroll to chunk
student --> UC6_4
@enduml
```

#### UC-007: Switch AI Provider

- **Actor(s):** Radiology Student
- **Goal:** Change the AI backend used for answer generation without re-indexing
- **Preconditions:** At least one provider is configured (Claude API key in .env, Ollama running locally, or Gemini API key)
- **Success Scenario:**
  1. Student clicks the Provider Selector dropdown in the top bar
  2. Student selects a different provider (e.g., switches from Claude to Ollama)
  3. System validates the selected provider is available (API key present or local service reachable)
  4. Subsequent chat queries use the new provider for generation
  5. Chat Panel shows provider indicator badge
- **Extensions/Alternatives:**
  - 3a. Selected provider unavailable (missing key, Ollama not running) → system shows error toast and reverts to previous provider
  - 4a. Provider does not support vision → image results are excluded from the prompt, text-only answer generated
- **Postconditions:** All subsequent queries use the selected provider; retrieval pipeline unchanged

##### Use Case Diagram

```plantuml
@startuml UC-007 Switch AI Provider
left to right direction
skinparam actorStyle awesome

actor "Radiology Student" as student

rectangle "Radiology RAG System" {
  usecase "Select Provider" as UC7_1
  usecase "Validate Availability" as UC7_2
  usecase "Update Session Config" as UC7_3
  usecase "Generate with\nNew Provider" as UC7_4
}

student --> UC7_1
UC7_1 --> UC7_2
UC7_2 --> UC7_3
UC7_3 --> UC7_4
@enduml
```

## Risks & Mitigations

| # | Risk | Impact | Likelihood | Mitigation |
|---|------|--------|------------|------------|
| 1 | **High memory usage from dual ML models** — Loading BioMedBERT + BiomedCLIP simultaneously may exceed available RAM on machines with < 16GB | Ingestion fails or system OOM-kills | Medium | Document 16GB RAM minimum; lazy-load models (load BioMedBERT for text phase, unload before loading BiomedCLIP for image phase); provide config option to disable image embedding |
| 2 | **Poor OCR quality on degraded scans** — Pytesseract produces low-accuracy text from low-resolution or noisy radiology scans, polluting the vector store | Irrelevant search results, misleading citations | Medium | Log OCR confidence scores per page; skip pages below configurable confidence threshold; flag low-confidence chunks in metadata for user review |
| 3 | **Claude API cost escalation** — High-volume queries with base64 images (especially large CT/MRI slices) consume significant tokens | Unexpected API bills | Medium | Use claude-haiku-4-5-20251001 (cheapest model); enable prompt_caching (90% cost reduction); limit to max 3 images per query; resize images before base64 encoding (max 1024px) |
| 4 | **pgvector performance at extreme scale** — Tables exceeding 10M+ vectors may experience slower HNSW build times and increased memory usage | Slow ingestion and query latency | Low | Per-folder table partitioning limits individual table size; configurable HNSW parameters (m, ef_construction); periodic VACUUM and REINDEX maintenance |
| 5 | **PHI/PII in study notes** — Radiologist notes may contain patient identifiers that get indexed and sent to Claude API | Privacy violation | High | Prominent de-identification warning in README and first-run UI dialog; disclaimer banner; all storage local; user responsibility to de-identify before indexing |

## Constraints & Assumptions

| # | Type | Description | Rationale |
|---|------|-------------|-----------|
| 1 | Constraint | Frontend MUST use plain JavaScript (.js/.jsx) — zero TypeScript files, no tsconfig.json, no @types packages | Explicit project requirement to reduce complexity and build tooling overhead |
| 2 | Constraint | PostgreSQL + pgvector is the primary vector store; ChromaDB is permitted only as an optional local development fallback | pgvector reliably handles multi-GB corpora with HNSW indexing; ChromaDB does not scale to production requirements |
| 3 | Constraint | All data remains local except API calls to Anthropic for generation; no external uploads of images or documents | Data privacy requirement for medical study materials |
| 4 | Assumption | The user's machine has at least 16GB RAM, 50GB free disk space, Docker Desktop installed, and a working internet connection for Claude API calls | Required for running dual ML models, storing extracted images, and containerised services |
| 5 | Assumption | Study notes have been de-identified by the user before indexing — the system does not perform automated PHI/PII detection or redaction | De-identification is the user's responsibility; automated PHI detection is out of scope for this personal study tool |
