---
post_title: "Design Modelling - Multimodal RAG for Radiologist Study Notes"
author1: "ShaukathAhmed"
post_slug: "radiology-rag-models"
ai_note: "AI-assisted UML design modelling"
summary: "UML diagrams for the Radiology RAG system: system context, component architecture, deployment, data flow, ERD, RAG pipeline, and sequence diagrams for all 7 use cases."
post_date: "2026-05-28"
---

## UML Models Overview

This document provides comprehensive visual models for the Multimodal Radiology RAG system. The diagrams are derived from two upstream documents:

- **spec.md**: Source of use case specifications (UC-001 through UC-007), actors, and functional requirements
- **design.md**: Source of architectural decisions, domain entities, technology stack, and AI requirements (AIR-XXX)

The document is organised into three sections: **Architectural Views** (static structure and deployment), **AI Architecture Diagrams** (RAG pipeline flows), and **Use Case Sequence Diagrams** (dynamic behaviour for each UC-XXX). Use case diagrams themselves remain in spec.md and are not duplicated here.

## Architectural Views

### System Context Diagram

```plantuml
@startuml System Context
skinparam rectangle {
  BackgroundColor<<system>> #4A90D9
  FontColor<<system>> white
  BackgroundColor<<external>> #E8E8E8
}

actor "Radiology Student" as student

rectangle "Radiology RAG System" <<system>> {
}

rectangle "Anthropic Claude API" <<external>> as claude
rectangle "Local Filesystem\n(Note Folders)" <<external>> as fs
rectangle "BioMedBERT Model\n(Local)" <<external>> as bert
rectangle "BiomedCLIP Model\n(Local)" <<external>> as clip

student --> [Radiology RAG System] : registers folders,\nasks questions,\ninspects sources
[Radiology RAG System] --> fs : reads PDFs, DOCX,\nTXT files;\nwrites extracted images
[Radiology RAG System] --> bert : text chunks →\n384-dim embeddings
[Radiology RAG System] --> clip : images →\n512-dim embeddings
[Radiology RAG System] --> claude : sends context +\nbase64 images;\nreceives streamed\nanswer tokens
@enduml
```

### Component Architecture Diagram

```mermaid
graph TB
    subgraph "Frontend Layer (React 18 + Vite)"
        APP[App.jsx]
        CP[ChatPanel.jsx]
        MB[MessageBubble.jsx]
        SS[SourceSidebar.jsx]
        IV[ImageViewer.jsx]
        FM[FolderManager.jsx]
        FS[FolderSelector.jsx]
        ID[IngestionDashboard.jsx]
        PS[ProviderSelector.jsx]
        MF[ModalityFilter.jsx]
        STORE[appStore.js - Zustand]
        API[client.js - axios + EventSource]
    end

    subgraph "Backend API Layer (FastAPI)"
        MAIN[main.py]
        RC[routers/chat.py - POST /chat SSE]
        RI[routers/ingest.py - POST /ingest, GET /status]
        RF[routers/folders.py - GET /folders, POST /register]
        CFG[config.py]
    end

    subgraph "Generation Layer"
        BP[base_provider.py - BaseProvider ABC]
        CPR[claude_provider.py]
        OPR[ollama_provider.py]
        GPR[gemini_provider.py]
    end

    subgraph "Retrieval Engine"
        TR[text_retriever.py - top-5 pgvector search]
        IR[image_retriever.py - top-3 pgvector search]
        FU[fusion.py - RRF re-ranking]
    end

    subgraph "Ingestion Pipeline"
        FSC[folder_scanner.py]
        PP[pdf_parser.py - PyMuPDF]
        IE[image_extractor.py - OCR]
        CH[chunker.py - 512 tokens]
        EM[embedder.py - BioMedBERT + BiomedCLIP]
        PI[parallel_ingestor.py - ThreadPoolExecutor]
        ST[state_tracker.py - SQLite]
    end

    subgraph "Vector Store Layer"
        PGV[pgvector_store.py]
        PG[(PostgreSQL 16 + pgvector)]
        SQ[(SQLite - ingest_state.db)]
    end

    APP --> CP & SS & FM & ID
    CP --> MB
    SS --> IV
    CP & FM & ID --> API
    API --> STORE

    API -->|HTTP + SSE| MAIN
    MAIN --> RC & RI & RF

    RC --> FU
    RC --> BP
    BP --> CPR & OPR & GPR
    FU --> TR & IR
    TR & IR --> PGV
    PGV --> PG

    RI --> PI
    PI --> FSC --> PP & IE
    PP --> CH --> EM
    IE --> EM
    EM --> PGV
    PI --> ST
    ST --> SQ
```

### Deployment Architecture Diagram

```plantuml
@startuml Deployment Architecture
skinparam node {
  BackgroundColor #F5F5F5
}

node "Host Machine (Docker Desktop)" {

  node "docker-compose network (bridge)" {

    node "postgres:16-pgvector\nPort 5432 (internal only)" as pg {
      database "pgvector" as pgdb {
        collections "chest_text_vectors\nchest_image_vectors" as ct
        collections "neuro_text_vectors\nneuro_image_vectors" as nt
        collections "msk_text_vectors\nmsk_image_vectors" as mt
      }
      artifact "init_db.sql" as init
    }

    node "backend:fastapi\nPort 8000" as be {
      component "FastAPI + Uvicorn" as api
      component "Ingestion Pipeline" as ingest
      component "Retrieval Engine" as retrieve
      component "Provider Layer" as providers
      component "BioMedBERT (local)" as bert
      component "BiomedCLIP (local)" as clip
    }

    node "frontend:vite\nPort 5173" as fe {
      component "React 18 App" as react
      component "Tailwind + shadcn/ui" as css
    }
  }

  folder "data/ (host volume)" as data {
    folder "extracted_images/" as imgs
    file "ingest_state.db" as statedb
  }

  file ".env\n(ANTHROPIC_API_KEY)" as env
}

cloud "Anthropic API" as claude

fe -[#blue]-> be : HTTP + SSE\n(CORS: localhost:5173)
be -[#green]-> pg : psycopg2\n(internal:5432)
be -[#orange]--> claude : HTTPS\n(claude-haiku-4-5-20251001)
be --> data : read/write images,\nSQLite state
env ..> be : python-dotenv
init ..> pg : auto-exec on\nfirst start
@enduml
```

### Data Flow Diagram

```plantuml
@startuml Data Flow
skinparam rectangle {
  BackgroundColor #FAFAFA
}

' External entities
rectangle "Note Folders\n(PDFs, DOCX, TXT)" as src
rectangle "Radiology Student" as user
rectangle "Claude API" as claude

' Processes
rectangle "1.0\nFolder Scanner" as p1
rectangle "2.0\nDocument Parser\n(PyMuPDF, python-docx)" as p2
rectangle "3.0\nImage Extractor\n+ OCR (pytesseract)" as p3
rectangle "4.0\nText Chunker\n(512 tok, 50 overlap)" as p4
rectangle "5.0\nEmbedder\n(BioMedBERT + BiomedCLIP)" as p5
rectangle "6.0\nVector Store\n(pgvector upsert)" as p6
rectangle "7.0\nQuery Embedder" as p7
rectangle "8.0\nRetrieval Engine\n(text + image + hybrid)" as p8
rectangle "9.0\nFusion & Re-rank\n(RRF)" as p9
rectangle "10.0\nPrompt Assembly\n+ Claude Generation" as p10

' Data stores
database "pgvector\n(text_vectors,\nimage_vectors)" as pgv
database "SQLite\n(ingestion_state)" as sq
database "Local Disk\n(extracted_images/)" as disk

' Ingestion flow
src --> p1 : file paths
p1 --> p2 : PDF/DOCX/TXT files
p1 --> sq : register files\n(pending)
p2 --> p3 : pages with images
p2 --> p4 : extracted text
p3 --> disk : PNG images
p3 --> p4 : OCR text
p4 --> p5 : text chunks
p3 --> p5 : image files
p5 --> p6 : 384d text vectors\n+ 512d image vectors
p6 --> pgv : upsert with metadata
p6 --> sq : update status\n(done/error)

' Query flow
user --> p7 : natural language question
p7 --> p8 : query embedding (384d + 512d)
p8 --> pgv : cosine search\n+ tsvector search
pgv --> p8 : top-5 text\n+ top-3 images
p8 --> p9 : ranked results
p9 --> p10 : fused context\n+ base64 images
p10 --> claude : system prompt\n+ context + images
claude --> p10 : streamed tokens
p10 --> user : SSE stream\nwith citations
@enduml
```

### Logical Data Model (ERD)

```mermaid
erDiagram
    RegisteredFolder {
        text name PK
        text path UK
        int size_bytes
        int file_count
        text index_status
        text created_at
    }

    IngestionState {
        text folder_name FK
        text file_path
        text file_hash
        text status
        int chunks_done
        int total_chunks
        text started_at
        text completed_at
    }

    TextVector {
        bigint id PK
        vector_384 embedding
        text chunk_text
        text source_file
        int page_num
        text section
        text folder_name
        text file_hash
        timestamptz created_at
    }

    ImageVector {
        bigint id PK
        vector_512 embedding
        text image_path
        text source_file
        int page_num
        text folder_name
        timestamptz created_at
    }

    ChatMessage {
        text role
        text content
        json sources
        json images
        timestamptz timestamp
    }

    ConversationSession {
        json messages
        text provider
        json selected_folders
        text modality_filter
    }

    RegisteredFolder ||--o{ IngestionState : "tracks files"
    RegisteredFolder ||--o{ TextVector : "owns text vectors"
    RegisteredFolder ||--o{ ImageVector : "owns image vectors"
    ConversationSession ||--o{ ChatMessage : "contains messages"
```

### AI Architecture - RAG Pipeline Diagram

```mermaid
graph LR
    subgraph "Ingestion Pipeline (Offline)"
        D[Documents\nPDF/DOCX/TXT] --> PA[Parser\nPyMuPDF + docx]
        PA --> TE[Text Extraction]
        PA --> IE[Image Extraction]
        IE --> OCR[OCR\npytesseract]
        OCR --> TE
        TE --> CK[Chunker\n512 tok / 50 overlap\nSection boundaries]
        CK --> TEmb[BioMedBERT\n384-dim vectors]
        IE --> IEmb[BiomedCLIP\n512-dim vectors]
        TEmb --> PG[(pgvector\ntext_vectors)]
        IEmb --> PG2[(pgvector\nimage_vectors)]
    end

    subgraph "Query Pipeline (Online)"
        Q[User Question] --> QEmb[Query Embedding\nBioMedBERT + BiomedCLIP]
        QEmb --> VS[Vector Search\npgvector cosine top-k]
        QEmb --> FTS[Full-Text Search\ntsvector ts_rank]
        VS --> RRF[Reciprocal Rank\nFusion]
        FTS --> RRF
        RRF --> CTX[Context Assembly\ntop-5 text + top-3 images]
        CTX --> SP[System Prompt\nRadiology assistant\ncache_control: ephemeral]
        SP --> CM[Conversation Memory\nlast 5 exchanges]
        CM --> CLAUDE[Claude API\nclaude-haiku-4-5-20251001\nvision enabled]
        CLAUDE --> SSE[SSE Stream\nwith citations]
        SSE --> UI[React Chat Panel]
    end

    subgraph "Guardrails"
        G1[Context-only answering]
        G2[No diagnosis / treatment]
        G3[Citation enforcement]
        G4[max_tokens: 8192]
        G5[Circuit breaker: 3 failures / 30s cooldown]
        G6[Max 3 images / 1024px resize]
    end
```

### Use Case Sequence Diagrams

### UC-001: Register and Ingest Note Folder

**Source**: [spec.md#UC-001](.propel/context/docs/spec.md#UC-001)

```mermaid
sequenceDiagram
    participant Student as Radiology Student
    participant React as React UI<br>(FolderManager)
    participant API as FastAPI<br>(folders router)
    participant Ingestor as parallel_ingestor<br>(ThreadPoolExecutor)
    participant Scanner as folder_scanner
    participant Parser as pdf_parser /<br>image_extractor
    participant Embedder as embedder<br>(BioMedBERT + BiomedCLIP)
    participant PGVector as pgvector_store<br>(PostgreSQL)
    participant SQLite as state_tracker<br>(SQLite)

    Note over Student,SQLite: UC-001 - Register and Ingest Note Folder

    Student->>React: Click "Add Folder", enter path
    React->>API: POST /folders/register {path}
    API->>API: Validate folder exists
    alt Folder not found
        API-->>React: 400 "Folder path does not exist"
        React-->>Student: Show validation error
    end
    API->>SQLite: Insert into registered_folders
    API-->>React: 201 {folder_name, status: "pending"}

    React->>API: POST /ingest/folder {folder_name}
    API->>Ingestor: Start ingestion thread

    Ingestor->>Scanner: Scan folder recursively
    Scanner-->>Ingestor: List of PDF, DOCX, TXT files
    Ingestor->>PGVector: CREATE TABLE {folder}_text_vectors, {folder}_image_vectors
    Ingestor->>SQLite: Insert file records (status: pending)

    loop For each file (parallel, max 4 workers)
        Ingestor->>SQLite: Update status: in_progress
        Ingestor->>Parser: Extract text + images page by page
        alt Corrupt file
            Parser-->>Ingestor: Error
            Ingestor->>SQLite: Update status: error
            Note over Ingestor: Skip file, continue
        end
        Parser-->>Ingestor: Text pages + image files
        Ingestor->>Embedder: Embed text chunks (BioMedBERT, 384d)
        Ingestor->>Embedder: Embed images (BiomedCLIP, 512d)
        Embedder-->>Ingestor: Text + image vectors
        Ingestor->>PGVector: Upsert vectors with metadata
        Ingestor->>SQLite: Update status: done, chunks_done++
    end

    loop Every 2 seconds
        React->>API: GET /ingest/status
        API->>SQLite: Query progress
        SQLite-->>API: {percentage, files_done, ETA, errors}
        API-->>React: Ingestion progress
        React-->>Student: Update progress bar + ETA
    end

    Ingestor-->>API: Ingestion complete
    API->>SQLite: Update folder index_status: indexed
    React-->>Student: Show "Indexed" with file/vector counts
```

### UC-002: Ask Text-Based Question

**Source**: [spec.md#UC-002](.propel/context/docs/spec.md#UC-002)

```mermaid
sequenceDiagram
    participant Student as Radiology Student
    participant React as React UI<br>(ChatPanel)
    participant API as FastAPI<br>(chat router)
    participant Embedder as embedder<br>(BioMedBERT)
    participant TextRet as text_retriever<br>(pgvector)
    participant FTS as PostgreSQL<br>(tsvector)
    participant Fusion as fusion<br>(RRF)
    participant Provider as claude_provider
    participant Claude as Claude API

    Note over Student,Claude: UC-002 - Ask Text-Based Question

    Student->>React: Type question, select folders, set modality
    React->>API: POST /chat {message, folders, modality: "text", provider: "claude"}

    API->>API: Load conversation memory (last 5 exchanges)

    alt API key missing
        API-->>React: 401 "ANTHROPIC_API_KEY not configured"
        React-->>Student: Show config error
    end

    API->>Embedder: Embed question (BioMedBERT, 384d)
    Embedder-->>API: Query vector (384d)

    API->>TextRet: Search selected folder tables (top-5, cosine)
    TextRet-->>API: Top-5 text chunks with metadata

    API->>FTS: Full-text search (tsvector, ts_rank)
    FTS-->>API: FTS-ranked results

    API->>Fusion: Fuse vector + FTS results (RRF)
    Fusion-->>API: Re-ranked top-5 chunks

    API->>Provider: Assemble prompt: system + memory + chunks
    Provider->>Claude: API call with prompt_caching on system prompt
    
    alt Rate limit hit
        Claude-->>Provider: 429 Rate Limited
        Provider-->>API: Error with retry-after
        API-->>React: SSE error event
        React-->>Student: Show rate limit message
    end

    loop Stream tokens
        Claude-->>Provider: Token chunk
        Provider-->>API: Token
        API-->>React: SSE data event
        React-->>Student: Render streaming markdown + citations
    end

    API->>API: Append exchange to conversation memory
    React->>React: Populate Source Sidebar with cited chunks
```

### UC-003: Ask Image-Based Question

**Source**: [spec.md#UC-003](.propel/context/docs/spec.md#UC-003)

```mermaid
sequenceDiagram
    participant Student as Radiology Student
    participant React as React UI<br>(ChatPanel + Sidebar)
    participant API as FastAPI<br>(chat router)
    participant TEmbedder as embedder<br>(BioMedBERT)
    participant IEmbedder as embedder<br>(BiomedCLIP)
    participant TextRet as text_retriever
    participant ImgRet as image_retriever
    participant Fusion as fusion (RRF)
    participant Provider as claude_provider
    participant Claude as Claude API
    participant Disk as Local Disk<br>(extracted_images/)

    Note over Student,Disk: UC-003 - Ask Image-Based Question

    Student->>React: Type image query, set modality: "both"
    React->>API: POST /chat {message, folders, modality: "both"}

    API->>TEmbedder: Embed question (BioMedBERT, 384d)
    TEmbedder-->>API: Text query vector
    API->>IEmbedder: Embed question (BiomedCLIP, 512d)
    IEmbedder-->>API: Image query vector

    API->>TextRet: Search text tables (top-5)
    TextRet-->>API: Top-5 text chunks
    API->>ImgRet: Search image tables (top-3)
    ImgRet-->>API: Top-3 image records

    API->>Fusion: Fuse text + image results
    Fusion-->>API: Re-ranked combined results

    loop For each top-3 image
        API->>Disk: Read image file
        alt Image missing
            Disk-->>API: File not found
            Note over API: Log error, skip image
        end
        Disk-->>API: Image bytes
        API->>API: Resize to max 1024px, encode base64
    end

    API->>Provider: Assemble vision prompt: system + chunks + base64 images
    Provider->>Claude: API call with vision enabled

    loop Stream tokens
        Claude-->>Provider: Token chunk
        Provider-->>API: Token
        API-->>React: SSE data event
        React-->>Student: Render answer with image citations
    end

    React->>React: Show image thumbnails in Source Sidebar
    Student->>React: Click image thumbnail
    React-->>Student: Open fullscreen lightbox
```

### UC-004: Cross-Folder Comparative Search

**Source**: [spec.md#UC-004](.propel/context/docs/spec.md#UC-004)

```mermaid
sequenceDiagram
    participant Student as Radiology Student
    participant React as React UI<br>(FolderSelector + ChatPanel)
    participant API as FastAPI<br>(chat router)
    participant Embedder as embedder<br>(BioMedBERT)
    participant PGVector as pgvector_store<br>(PostgreSQL)
    participant Fusion as fusion (RRF)
    participant Provider as claude_provider
    participant Claude as Claude API

    Note over Student,Claude: UC-004 - Cross-Folder Comparative Search

    Student->>React: Select folders [chest, neuro], type comparative question
    React->>API: POST /chat {message, folders: ["chest","neuro"], modality: "both"}

    API->>Embedder: Embed question (384d)
    Embedder-->>API: Query vector

    par Search chest tables
        API->>PGVector: SELECT FROM chest_text_vectors (top-5)
        PGVector-->>API: Chest text results
        API->>PGVector: SELECT FROM chest_image_vectors (top-3)
        PGVector-->>API: Chest image results
    and Search neuro tables
        API->>PGVector: SELECT FROM neuro_text_vectors (top-5)
        PGVector-->>API: Neuro text results
        API->>PGVector: SELECT FROM neuro_image_vectors (top-3)
        PGVector-->>API: Neuro image results
    end

    API->>Fusion: UNION + RRF re-rank all results, preserve folder provenance
    Fusion-->>API: Cross-folder ranked results with folder labels

    API->>Provider: Assemble prompt with folder-labelled sources
    Provider->>Claude: API call

    loop Stream tokens
        Claude-->>Provider: Token chunk
        Provider-->>API: Token
        API-->>React: SSE data event
        React-->>Student: Render comparative answer with per-folder citations
    end

    React->>React: Group Source Sidebar chunks by folder
```

### UC-005: Monitor Ingestion Progress

**Source**: [spec.md#UC-005](.propel/context/docs/spec.md#UC-005)

```mermaid
sequenceDiagram
    participant Student as Radiology Student
    participant React as React UI<br>(IngestionDashboard)
    participant API as FastAPI<br>(ingest router)
    participant SQLite as state_tracker<br>(SQLite)
    participant Ingestor as parallel_ingestor

    Note over Student,Ingestor: UC-005 - Monitor Ingestion Progress

    Student->>React: Open Ingestion Dashboard

    alt No ingestion jobs
        React->>API: GET /ingest/status
        API->>SQLite: Query all folder statuses
        SQLite-->>API: Empty result
        API-->>React: {folders: []}
        React-->>Student: Show empty state "Register a folder to begin"
    end

    loop Poll every 2 seconds
        React->>API: GET /ingest/status
        API->>SQLite: Query per-folder progress
        SQLite-->>API: [{folder, pct, files_done, total, eta, errors}]
        API-->>React: Per-folder status array
        React-->>Student: Update progress bars, ETA, error counts
    end

    Student->>React: Click "Pause" on folder
    React->>API: POST /ingest/pause {folder_name}
    API->>Ingestor: Set pause flag for folder thread
    Ingestor->>Ingestor: Complete current file, then pause
    API-->>React: {status: "paused"}
    React-->>Student: Show "Paused" badge

    Student->>React: Click "Resume" on folder
    React->>API: POST /ingest/resume {folder_name}
    API->>Ingestor: Clear pause flag
    Ingestor->>Ingestor: Resume processing next file
    API-->>React: {status: "indexing"}
    React-->>Student: Resume progress bar animation

    Student->>React: Click "Error Log"
    React->>API: GET /ingest/errors {folder_name}
    API->>SQLite: Query files with status: error
    SQLite-->>API: [{file_path, error_message}]
    API-->>React: Error list
    React-->>Student: Show error log modal
```

### UC-006: View Source Citations and Images

**Source**: [spec.md#UC-006](.propel/context/docs/spec.md#UC-006)

```mermaid
sequenceDiagram
    participant Student as Radiology Student
    participant ChatPanel as React UI<br>(ChatPanel)
    participant Sidebar as React UI<br>(SourceSidebar)
    participant Lightbox as React UI<br>(ImageViewer)
    participant API as FastAPI
    participant Disk as Local Disk<br>(extracted_images/)

    Note over Student,Disk: UC-006 - View Source Citations and Images

    Student->>ChatPanel: Read answer with citation badges
    ChatPanel->>Sidebar: Pass cited chunks + image paths to sidebar

    Sidebar->>Sidebar: Render text chunks with metadata<br>(folder, file, page, section)
    Sidebar->>API: Request image thumbnails
    API->>Disk: Read image files
    alt Image file deleted
        Disk-->>API: File not found
        API-->>Sidebar: 404
        Sidebar-->>Student: Show "Image not found" placeholder
    end
    Disk-->>API: Image bytes
    API-->>Sidebar: Image data
    Sidebar-->>Student: Display text chunks + image thumbnails

    Student->>ChatPanel: Click citation badge "[chest/CT.pdf, p.4]"
    ChatPanel->>Sidebar: Scroll to and highlight matching chunk
    Sidebar-->>Student: Highlighted chunk visible

    Student->>Sidebar: Click image thumbnail
    Sidebar->>Lightbox: Open with full-resolution image
    Lightbox-->>Student: Fullscreen image with zoom/pan
    Student->>Lightbox: Close lightbox
    Lightbox-->>Student: Return to chat view
```

### UC-007: Switch AI Provider

**Source**: [spec.md#UC-007](.propel/context/docs/spec.md#UC-007)

```mermaid
sequenceDiagram
    participant Student as Radiology Student
    participant React as React UI<br>(ProviderSelector)
    participant Store as Zustand Store
    participant API as FastAPI<br>(chat router)
    participant NewProvider as Selected Provider<br>(e.g., Ollama)

    Note over Student,NewProvider: UC-007 - Switch AI Provider

    Student->>React: Click Provider Selector dropdown
    React-->>Student: Show options: Claude, Ollama, Gemini

    Student->>React: Select "Ollama"
    React->>API: POST /providers/validate {provider: "ollama"}

    alt Provider unavailable
        API->>NewProvider: Health check
        NewProvider-->>API: Connection refused
        API-->>React: 503 "Ollama not running"
        React-->>Student: Error toast, revert to previous provider
    end

    API->>NewProvider: Health check
    NewProvider-->>API: 200 OK
    API-->>React: {provider: "ollama", vision_supported: false}

    React->>Store: Update active provider to "ollama"
    Store-->>React: State updated

    React-->>Student: Show provider badge "Ollama"

    Note over React: If provider lacks vision support,<br>image results excluded from prompts

    Student->>React: Ask next question
    React->>API: POST /chat {message, provider: "ollama"}
    API->>NewProvider: Generate response (text-only if no vision)
    NewProvider-->>API: Response tokens
    API-->>React: SSE stream
    React-->>Student: Render answer (text-only mode)
```
