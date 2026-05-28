# Task — task_001_infra_docker_compose_setup

## Requirement Reference
- User Story: us_001
- Story Location: .propel/context/tasks/EP-TECH/us_001/us_001.md
- Acceptance Criteria:
    - AC-1: Three services start on `docker-compose up`: `postgres` (pgvector, internal only), `backend` (FastAPI, :8000), `frontend` (Vite, :5173)
    - AC-2: `init_db.sql` auto-executes on first PostgreSQL start, creating `pgvector` and `pg_trgm` extensions
    - AC-3: All services operational within 60 seconds
    - AC-4: PostgreSQL port 5432 NOT exposed to host network (internal Docker network only)
    - AC-5: `backend` service has `depends_on: postgres` ensuring ordered startup
- Edge Cases:
    - Port 8000 or 5173 already in use → Docker logs surface binding error; no silent failure
    - `init_db.sql` executed on DB with pgvector already installed → `CREATE EXTENSION IF NOT EXISTS` prevents duplicate error
    - PostgreSQL restart → Data persists via named Docker volume; `init_db.sql` does NOT re-run (init dir runs once per volume)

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

## AI References (AI Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **AI Impact** | No |
| **AIR Requirements** | N/A |
| **AI Pattern** | N/A |
| **Prompt Template Path** | N/A |
| **Guardrails Config** | N/A |
| **Model Provider** | N/A |

## Mobile References (Mobile Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **Mobile Impact** | No |
| **Platform Target** | N/A |
| **Min OS Version** | N/A |
| **Mobile Framework** | N/A |

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Frontend | React 18 + Vite | React 18.3, Vite 5.x |
| Backend | FastAPI + Uvicorn | FastAPI 0.115, Uvicorn 0.32 |
| Database | PostgreSQL + pgvector | PG 16, pgvector 0.7+ |
| Infrastructure | Docker + Docker Compose | Docker 27, Compose 2.x |
| Security | python-dotenv | 1.0 |

## Task Overview
Bootstrap the containerised development environment from scratch. Create `docker-compose.yml` defining three services with correct networking (PostgreSQL internal-only, backend and frontend host-exposed). Create `init_db.sql` run once on first volume mount to provision `pgvector` and `pg_trgm` extensions. Create minimal `Dockerfile` for backend (FastAPI/Uvicorn) and frontend (Vite dev server). Create `.env.example` with all required variables documented. Create `.gitignore` excluding `.env`, `data/`, and `node_modules/`.

## Dependent Tasks
- None (this is the foundational task; all other tasks depend on this)

## Impacted Components
| Component | Action | Notes |
|-----------|--------|-------|
| `docker-compose.yml` | CREATE | Root-level Compose file defining all three services |
| `init_db.sql` | CREATE | PostgreSQL initialisation script (pgvector + pg_trgm) |
| `backend/Dockerfile` | CREATE | FastAPI container using python:3.11-slim base image |
| `frontend/Dockerfile` | CREATE | Vite dev server using node:20-alpine base image |
| `backend/requirements.txt` | CREATE | Python dependencies (FastAPI, Uvicorn, python-dotenv — minimal for this story) |
| `.env.example` | CREATE | Documented env vars without real values |
| `.gitignore` | CREATE | Exclude `.env`, `data/`, `node_modules/`, `__pycache__/`, `*.pyc` |
| `data/` | CREATE | Empty directory placeholder (`.gitkeep`) for extracted images |

## Implementation Plan
1. Create root `.gitignore` covering Python, Node, and project-specific paths
2. Create `.env.example` documenting all environment variables needed by all services
3. Create `init_db.sql` with idempotent extension creation for `pgvector` and `pg_trgm`
4. Create `backend/Dockerfile` using `python:3.11-slim`, installing requirements.txt, exposing port 8000
5. Create `backend/requirements.txt` with the minimal dependencies needed to run the FastAPI health check (`fastapi`, `uvicorn[standard]`, `python-dotenv`)
6. Create `backend/main.py` with a minimal FastAPI app and `GET /health` endpoint (required for healthcheck in docker-compose.yml)
7. Create `frontend/Dockerfile` using `node:20-alpine`, running `npm install` and `npm run dev`, exposing port 5173
8. Create `docker-compose.yml` wiring the three services with correct volumes, networks, environment variables, and healthchecks
9. Create `data/.gitkeep` to ensure the data directory is tracked in git

## Current Project State
```
rag/
├── README.md
└── requirement.text
```

## Expected Changes
| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | docker-compose.yml | Three-service Compose definition (postgres, backend, frontend) |
| CREATE | init_db.sql | Idempotent pgvector + pg_trgm extension provisioning |
| CREATE | backend/Dockerfile | Python 3.11-slim FastAPI container |
| CREATE | backend/requirements.txt | Minimal Python deps (fastapi, uvicorn[standard], python-dotenv) |
| CREATE | backend/main.py | Minimal FastAPI app with GET /health endpoint |
| CREATE | frontend/Dockerfile | Node 20-alpine Vite dev server container |
| CREATE | .env.example | All environment variables documented without real values |
| CREATE | .gitignore | Python/Node/project ignore rules |
| CREATE | data/.gitkeep | Ensures data/ directory is tracked by git |

## External References
- Docker Compose reference: https://docs.docker.com/compose/compose-file/
- pgvector Docker image: https://hub.docker.com/r/pgvector/pgvector
- python:3.11-slim: https://hub.docker.com/_/python
- node:20-alpine: https://hub.docker.com/_/node
- FastAPI docs: https://fastapi.tiangolo.com/

## Build Commands
```bash
# Start all services
docker-compose up

# Start detached
docker-compose up -d

# View logs
docker-compose logs -f

# Stop and remove containers
docker-compose down

# Rebuild images after Dockerfile changes
docker-compose up --build
```

## Implementation Validation Strategy
- [ ] Unit tests pass
- [ ] `docker-compose config` validates YAML syntax with no errors
- [ ] `docker-compose up` starts all three services with zero errors
- [ ] `docker inspect <postgres_container> | grep PortBindings` confirms no host port published for 5432
- [ ] `docker exec <postgres_container> psql -U postgres -c "\dx"` confirms pgvector and pg_trgm are listed
- [ ] `curl http://localhost:8000/health` returns `{"status":"ok"}` after startup
- [ ] `curl http://localhost:5173` returns Vite default HTML after startup
- [ ] Total time from `docker-compose up` to all services healthy is under 60 seconds

## Implementation Checklist
- [ ] `.gitignore` created with Python, Node, and project-specific patterns
- [ ] `.env.example` created with all required variables and inline comments
- [ ] `init_db.sql` created with `CREATE EXTENSION IF NOT EXISTS vector` and `CREATE EXTENSION IF NOT EXISTS pg_trgm`
- [ ] `backend/requirements.txt` created with `fastapi`, `uvicorn[standard]`, `python-dotenv`
- [ ] `backend/Dockerfile` created using `python:3.11-slim`, `COPY requirements.txt`, `RUN pip install`, `CMD uvicorn`
- [ ] `backend/main.py` created with minimal FastAPI app and `GET /health` endpoint
- [ ] `frontend/Dockerfile` created using `node:20-alpine` with `npm install` + `npm run dev`
- [ ] `docker-compose.yml` created with `postgres`, `backend`, `frontend` services
- [ ] `postgres` service uses `pgvector/pgvector:pg16` image, mounts `init_db.sql`, uses named volume, does NOT publish port 5432 to host
- [ ] `backend` service has `depends_on: [postgres]`, environment vars loaded from `.env` file section
- [ ] `frontend` service has `depends_on: [backend]` (optional; ensures build order)
- [ ] All three services on a single named Docker network
- [ ] `data/.gitkeep` created to track empty data directory
