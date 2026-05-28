# Task — task_004_repo_config_onboarding

## Requirement Reference
- User Story: us_004
- Story Location: .propel/context/tasks/EP-TECH/us_004/us_004.md
- Acceptance Criteria:
    - AC-1: .gitignore excludes .env, data/, node_modules/, __pycache__/, *.pyc, .venv/, .vscode/, .idea/
    - AC-2: .env.example documents ANTHROPIC_API_KEY, DATABASE_URL, POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB with placeholder values and descriptive comments
    - AC-3: README.md contains setup instructions — clone, copy .env.example → .env, fill credentials, run docker-compose up
    - AC-4: .gitignore causes data/ and .env to be invisible to git status after creation
- Edge Cases:
    - .env committed without .gitignore: resolved by ensuring .gitignore is committed first (tracked in git from initial commit)
    - .env.example out of sync: README documents canonical variable list with cross-reference to .env.example

## Design References
| Reference Type | Value |
|----------------|-------|
| **UI Impact** | No |
| **Figma URL** | N/A |
| **Screen Spec** | N/A |
| **UXR Requirements** | N/A |

## AI References
| Reference Type | Value |
|----------------|-------|
| **AI Impact** | No |

## Mobile References
| Reference Type | Value |
|----------------|-------|
| **Mobile Impact** | No |

## Applicable Technology Stack
| Layer | Technology | Notes |
|-------|------------|-------|
| Infrastructure | Docker Compose | postgres service env vars |
| Config | .env / python-dotenv | POSTGRES_* vars needed |
| Documentation | Markdown (README.md) | Developer onboarding |

## Task Overview
Four targeted changes: (1) add POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB to .env.example; (2) update docker-compose.yml postgres service to read POSTGRES_USER and POSTGRES_DB from env (currently hardcoded); (3) add .vscode/ to .gitignore (currently missing from AC-1); (4) rewrite README.md with project-specific Radiology RAG onboarding guide replacing the PropelIQ framework template.

## Impacted Components
| Component | Action | Notes |
|-----------|--------|-------|
| `.env.example` | MODIFY | Add POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB |
| `docker-compose.yml` | MODIFY | Use ${POSTGRES_USER} and ${POSTGRES_DB} env vars for postgres service |
| `.gitignore` | MODIFY | Add .vscode/ directory exclusion |
| `README.md` | MODIFY | Replace with Radiology RAG project onboarding guide |

## Implementation Plan
1. Update `.env.example` — add three postgres vars with placeholder values and comments
2. Update `docker-compose.yml` postgres service to use `${POSTGRES_USER:-postgres}` and `${POSTGRES_DB:-radiology_rag}` (consistent with POSTGRES_PASSWORD pattern)
3. Update `.gitignore` — add `.vscode/` rule before IDE section
4. Rewrite `README.md` with: project overview, prerequisites, quickstart (5 steps), services table, env var reference, project structure, and development commands

## Expected Changes
| Action | File | Description |
|--------|------|-------------|
| MODIFY | .env.example | Add POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB |
| MODIFY | docker-compose.yml | Postgres service reads POSTGRES_USER and POSTGRES_DB from env |
| MODIFY | .gitignore | Add .vscode/ |
| MODIFY | README.md | Full project onboarding guide |

## Implementation Checklist
- [x] .env.example contains POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB
- [x] docker-compose.yml postgres.environment uses ${POSTGRES_USER:-postgres} and ${POSTGRES_DB:-radiology_rag}
- [x] .gitignore contains .vscode/ pattern
- [x] README.md contains clone / cp .env.example / docker-compose up instructions
- [x] README.md lists all required environment variables
