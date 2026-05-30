# Task - TASK_001

## Requirement Reference
- User Story: us_037
- Story Location: .propel/context/tasks/EP-009/us_037/us_037.md
- Acceptance Criteria:
    - AC-4: Pydantic settings validation rejects any DATABASE_URL containing cloud provider hostnames (`amazonaws.com`, `azure.com`, `supabase.io`, `neon.tech`)
    - AC-3: `.env.example` documents `ANTHROPIC_API_URL=https://api.anthropic.com` as the only permitted external endpoint
- Edge Case:
    - `DATABASE_URL` starting with `postgresql+psycopg2://` (async driver prefix) must also be accepted as long as it does not target a cloud host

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
| Backend | Python / FastAPI | 3.11 / 0.115.0 |
| Settings | pydantic-settings | 2.5.2 |
| Validation | pydantic | 2.9.2 |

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
Extend the existing `database_url_must_be_postgresql` Pydantic field validator in `config.py` to also reject `DATABASE_URL` values that contain known cloud-hosted database domain names. The current validator only confirms the `postgresql://` scheme prefix; it does not prevent a misconfiguration that points to a cloud-managed Postgres instance on `*.amazonaws.com`, `*.azure.com`, `*.supabase.io`, or `*.neon.tech`. Add the cloud-host rejection block to the same validator to keep validation centralised.

Also update `.env.example` to document `ANTHROPIC_API_URL=https://api.anthropic.com` (AC-3).

## Dependent Tasks
- None

## Impacted Components
- `backend/config.py` — `database_url_must_be_postgresql` validator
- `.env.example` — add `ANTHROPIC_API_URL` entry

## Implementation Plan
1. In `config.py`, inside `database_url_must_be_postgresql`, after the existing scheme check add a loop over `_REMOTE_DB_HOSTS = ("amazonaws.com", "azure.com", "supabase.io", "neon.tech")` and raise `ValueError` if any token appears in the lower-cased URL value.
2. In `.env.example`, under the `# ── Anthropic API` section, add `ANTHROPIC_API_URL=https://api.anthropic.com`.

## Current Project State
```
backend/
  config.py          ← modify validator
.env.example         ← add ANTHROPIC_API_URL line
```

## Expected Changes
| Action | File Path | Description |
|--------|-----------|-------------|
| MODIFY | backend/config.py | Extend `database_url_must_be_postgresql` to reject cloud hostnames |
| MODIFY | .env.example | Add `ANTHROPIC_API_URL=https://api.anthropic.com` under Anthropic section |

## External References
- [OWASP A05 — Security Misconfiguration](https://owasp.org/Top10/A05_2021-Security_Misconfiguration/)

## Build Commands
- `cd backend && python -m pytest tests/test_config.py -v`

## Implementation Validation Strategy
- [ ] Unit tests pass
- [ ] `Settings(database_url="postgresql://postgres:pass@mydb.amazonaws.com:5432/db", anthropic_api_key="sk-test")` raises `ValueError`
- [ ] `Settings(database_url="postgresql://postgres:pass@postgres:5432/radiology_rag", anthropic_api_key="sk-test")` is accepted

## Implementation Checklist
- [ ] Add `_REMOTE_DB_HOSTS` tuple constant above the `Settings` class in `config.py`
- [ ] Extend `database_url_must_be_postgresql` validator body with cloud-host rejection
- [ ] Add `ANTHROPIC_API_URL=https://api.anthropic.com` to `.env.example`
