# Task - task_003_docker_compose_security_hardening

## Requirement Reference
- User Story: us_038
- Story Location: .propel/context/tasks/EP-009/us_038/us_038.md
- Acceptance Criteria:
    - AC-2: `.env` listed in `.gitignore` as explicit entry (already satisfied — verify)
    - AC-6: `docker-compose.yml` uses `env_file: .env` so `ANTHROPIC_API_KEY` is never hardcoded in the compose file
- Edge Case:
    - Key exposure via process listing: run container as non-root user with `security_opt: no-new-privileges:true` (documented in security README)
    - Docker Compose `environment:` block: `ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}` in `environment:` is variable substitution (not hardcoded); compose already has `env_file: .env`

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
| Infrastructure | Docker Compose | v2 |
| Container | Python 3.11-slim | - |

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

## Task Overview

Harden the `docker-compose.yml` backend service definition to mitigate the process-listing key exposure edge case. Add `security_opt: - no-new-privileges:true` to prevent privilege escalation. Add a non-root `user:` directive to the backend service (`1000:1000`) so the container runs unprivileged.

## Dependent Tasks
- None (can run in parallel with task_001 and task_002)

## Impacted Components
- `docker-compose.yml` — add `security_opt` and `user` directives to `backend` service

## Implementation Plan
1. In `docker-compose.yml`, under the `backend:` service, add:
   ```yaml
   security_opt:
     - no-new-privileges:true
   user: "1000:1000"
   ```
2. Verify that `env_file: .env` is already present (it is — no change needed).
3. Verify that `ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}` in the `environment:` block uses variable substitution, not a hardcoded key (it does — no change needed).

## Current Project State
```
docker-compose.yml          ← MODIFY: add security_opt and user to backend service
```

## Expected Changes
| Action | File Path | Description |
|--------|-----------|-------------|
| MODIFY | docker-compose.yml | Add `security_opt: - no-new-privileges:true` and `user: "1000:1000"` to `backend` service |

## External References
- Docker Compose security_opt: https://docs.docker.com/compose/compose-file/05-services/#security_opt
- Docker non-root containers: https://docs.docker.com/develop/develop-images/dockerfile_best-practices/#user

## Build Commands
- `docker-compose config` (validate compose file syntax)

## Implementation Validation Strategy
- [ ] `docker-compose config` validates without errors
- [ ] Backend container runs as non-root user

## Implementation Checklist
- [ ] Add `security_opt: - no-new-privileges:true` under backend service
- [ ] Add `user: "1000:1000"` under backend service
- [ ] Verify `env_file: .env` is present (no change required)
- [ ] Verify `ANTHROPIC_API_KEY` in `environment:` uses `${}` substitution (no change required)
