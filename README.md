# Radiology RAG

A local, single-user Multimodal Retrieval-Augmented Generation system for radiologist study notes. Combines a FastAPI backend, React 18 + Vite frontend, PostgreSQL 16 + pgvector, and the Anthropic Claude API to enable semantic search and AI-assisted Q&A over radiology documents and images.

---

## Prerequisites

| Tool | Minimum version |
|------|----------------|
| Docker Desktop | 27.x |
| Docker Compose | 2.x (bundled with Docker Desktop) |
| Git | any recent version |

No local Python or Node.js installation is required — all runtimes run inside Docker.

---

## Quickstart

```bash
# 1. Clone the repository
git clone <repo-url>
cd rag

# 2. Create your local environment file
cp .env.example .env

# 3. Fill in your credentials
#    Open .env and set ANTHROPIC_API_KEY, and optionally change POSTGRES_PASSWORD
#    All other defaults work for local development

# 4. Start all services
docker-compose up --build

# 5. Verify the stack is healthy
#    Frontend  →  http://localhost:5173
#    Backend   →  http://localhost:8000/health
```

All three services start in dependency order: PostgreSQL → Backend → Frontend.  
First startup builds Docker images and may take 2–3 minutes.

---

## Services

| Service | URL | Description |
|---------|-----|-------------|
| `frontend` | http://localhost:5173 | React 18 + Vite dev server |
| `backend` | http://localhost:8000 | FastAPI + Uvicorn REST API |
| `postgres` | internal only | PostgreSQL 16 + pgvector (no host port) |

> **Security note:** PostgreSQL port 5432 is intentionally not published to the host. It is accessible only within the internal Docker network (`rag_network`).

---

## Environment Variables

Copy `.env.example` to `.env` and fill in the required values.

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | **Yes** | — | Anthropic API key for Claude access |
| `POSTGRES_USER` | No | `postgres` | PostgreSQL superuser name |
| `POSTGRES_PASSWORD` | **Yes** | `postgres` | PostgreSQL password — change before production |
| `POSTGRES_DB` | No | `radiology_rag` | PostgreSQL database name |
| `DATABASE_URL` | No | derived | Full DSN — must match POSTGRES_* values above |
| `SQLITE_PATH` | No | `data/ingestion_state.db` | Ingestion state database path |
| `ALLOWED_BASE_PATH` | No | `/home` | Root path allowed for folder registration |
| `VITE_API_URL` | No | `http://localhost:8000` | Backend URL used by the frontend |

> **Never commit `.env` to source control.** The `.gitignore` excludes it automatically.

---

## Project Structure

```
rag/
├── backend/               FastAPI application (Python 3.11)
│   ├── main.py            Application entry point
│   ├── config.py          Pydantic settings / env validation
│   ├── routers/           API route handlers (chat, ingest, folders)
│   ├── requirements.txt   Runtime dependencies
│   └── Dockerfile
├── frontend/              React 18 + Vite application
│   ├── src/
│   │   ├── App.jsx        Root component
│   │   ├── index.css      Tailwind CSS directives
│   │   └── components/    UI components
│   ├── package.json
│   └── Dockerfile
├── data/                  Local-only: extracted images & SQLite state
│                          (excluded from git via .gitignore)
├── init_db.sql            PostgreSQL extension provisioning
├── docker-compose.yml     Service orchestration
└── .env.example           Environment variable template
```

---

## Development Commands

```bash
# Start all services (foreground)
docker-compose up

# Start detached
docker-compose up -d

# Rebuild images after Dockerfile or dependency changes
docker-compose up --build

# View live logs
docker-compose logs -f

# Stop and remove containers (data volume preserved)
docker-compose down

# Stop and remove containers AND delete the database volume
docker-compose down -v

# Run backend unit tests
docker-compose run --rm backend \
  sh -c "pip install -r requirements-test.txt && pytest tests/ -v"

# Run frontend unit tests
docker-compose run --rm frontend sh -c "npm install && npm run test"
```

---

## Security

- All credentials are loaded from `.env` via python-dotenv — never hardcoded.
- PostgreSQL is network-isolated (no host port binding).
- CORS is restricted to `http://localhost:5173` only.
- The only permitted outbound API call is to `api.anthropic.com`.



## Agentic Orchestrators

Agentic orchestrators automate multi-step workflows by sequentially invoking individual workflows, managing conditional branching, and providing unified progress tracking. Each orchestrator targets a specific phase of the development lifecycle.

| Orchestrator | Description | Handoff | Usage Example |
|--------------|-------------|---------|---------------|
| `discovery-agent` | Orchestrates technical discovery: `create-spec` → `design-architecture` → `design-model` → `create-figma-spec` [if UI] → `create-test-plan` | `/backlog-agent` | `/discovery-agent Project_Scope.md` |
| `backlog-agent` | Transforms specs into backlog: `create-epics` → `generate-wireframe` [optional] → `create-user-stories` | `/build-feature-agent` | `/backlog-agent --generate-wireframes` |
| `build-feature-agent` | Orchestrates user story implementation: `plan-development-tasks` → implement → analyze → UX review [if UI] → code review → unit tests | /devops-agent | `/build-feature-agent us_001` |
| `bug-fixing-agent` | Orchestrates bug resolution: `plan-bug-resolution` → identify test impact → implement → analyze → UX review [if UI] → code review → update tests [if needed] → run test suite | PR/Deploy | `/bug-fixing-agent bug_042` |
| `devops-agent` | Orchestrates DevOps phase: `plan-cloud-infrastructure` → `create-iac` → `plan-cicd-pipeline` → `create-pipeline-scripts` → `review-devops-security` | Artifacts ready for deployment | `/devops-agent --scope full` |
| `validation-agent` | Orchestrates test automation: `create-automation-test` → `generate-playwright-scripts` → test execution → validation report | `/pull-request` or `/devops-agent` | `/validation-agent --type both` |

## Instructions

| Instruction | Description |
|------|-------------|
| `ai-assistant-usage-policy` | Prevents cascade from wreaking havoc across your codebase. Prioritizes explicit user commands, factual verification over internal knowledge, and adherence to interaction philosophy. |
| `agile-methodology-guidelines` | Story breakdown best practices with max 5 story points per story (1 point = 8 hours), ensuring independent and deliverable standalone units. |
| `angular-development-standards` | Modern Angular patterns following official style guide with TypeScript strict mode, standalone components, signals, and reactive forms. |
| `aspnet-webapi-standards` | ASP.NET Core 9 REST API development with Controllers and Minimal API styles, proper routing, validation, and error handling. |
| `backend-development-standards` | Higher-level system design ensuring correctness under failure, evolvability, data integrity, observability, and production readiness. |
| `cicd-pipeline-standards` | CI/CD pipeline security and quality gates including SAST, SCA, container scanning, secrets detection, and deployment approvals. |
| `cloud-architecture-standards` | Well-Architected Framework patterns for multi-cloud providers covering networking, compute, security, and monitoring. |
| `code-anti-patterns` | Fast detection and prevention of common mistakes including god objects, circular dependencies, magic constants, and silent error swallowing. |
| `code-documentation-standards` | Self-explanatory code with minimal comments. Comment WHY, not WHAT. Write code that speaks for itself. |
| `csharp-coding-standards` | C# development standards with high-confidence suggestions, design decision documentation, and modern language feature usage. |
| `database-standards` | Higher-order data architecture covering modeling, normalization, indexing, query optimization, migration strategies, and operational quality. |
| `development-foundations` | Reference guidelines for analyzing existing tasks, understanding patterns, and maintaining consistency in task structure and naming conventions. |
| `dotnet-architecture-standards` | SOLID principles and .NET best practices for robust, maintainable systems with dependency injection, middleware patterns, and clean architecture. |
| `dry-principle-guidelines` | Enforces single-source-of-truth, prevents duplication, ensures minimal-impact changes. Anti-redundancy and surgical change rules for all artifacts. |
| `figma-design-standards` | Figma design standards for 6-page file structure, naming conventions, auto layout, component organization, and prototype flows. |
| `frontend-development-standards` | Advanced structural and operational frontend guidance covering styling, state management, component architecture, and build optimization. |
| `gitops-standards` | GitOps principles for declarative infrastructure, environment promotion, and automated reconciliation. |
| `iterative-development-guide` | Mandatory workflow process instructions requiring full review before execution and exact adherence without deviation. |
| `language-agnostic-standards` | Cross-language baseline applying KISS, YAGNI, fail-fast validation, size limits, naming clarity, error handling, and deterministic tests. |
| `markdown-styleguide` | Markdown content rules for headings, lists, code blocks, links, front matter, and proper formatting conventions. |
| `mcp-integration-standards` | MCP usage guidelines covering pagination policy for tools returning large lists, logs, files, or code with proper iteration patterns. |
| `performance-best-practices` | Performance optimization covering frontend (rendering, assets), backend (caching, async), and database (indexing, query) layers with measurement-first approach. |
| `playwright-standards` | Quick-reference checklist for Playwright locator priority, required patterns, forbidden patterns, and assertion usage. |
| `playwright-testing-guide` | Playwright testing focusing on stability, flakiness avoidance, suite sustainability, proper selectors, and explicit waits. |
| `playwright-typescript-guide` | Playwright code quality standards for test writing with TypeScript, including naming conventions and structure patterns. |
| `react-development-standards` | Modern React patterns following official documentation with hooks, functional components, context, and performance optimization. |
| `security-standards-owasp` | Enforces OWASP security best practices covering access control, encryption, injection prevention, secure configurations, and vulnerability management. |
| `software-architecture-patterns` | Architecture pattern selection matrix with guidance on layered, hexagonal, CQRS, event-driven, and microservices patterns. |
| `stored-procedure-standards` | SQL development standards for table/column naming (singular form), indexing, query optimization, and stored procedure best practices. |
| `terraform-iac-standards` | Terraform IaC standards for multi-cloud providers including module design, state management, and security patterns. |
| `template-implementation-guide` | Template structure compliance ensuring workflows produce outcomes following referenced template structure in `.propel/templates` folder. |
| `typescript-styleguide` | TypeScript development targeting 5.x/ES2022 with strict mode, type safety, modern syntax, and proper module organization. |
| `ui-ux-design-standards` | UI design and system guidance covering tokens, layout hierarchy, accessibility alignment, and interaction quality with users-first philosophy. |
| `uml-text-code-standards` | PlantUML and Mermaid diagram standards ensuring clarity, consistency, single-page focus, and proper notation usage. |
| `unit-testing-standards` | Test strategies by technology focusing on minimal tests during development, core user flows only, and strategic test placement. |
| `web-accessibility-standards` | WCAG 2.2 Level AA accessibility guidance ensuring semantic HTML, keyboard navigation, ARIA attributes, and color contrast compliance. |

## Templates

| Template | Description |
|----------|-------------|
| `automated-e2e-template` | E2E journey test workflow with session requirements, phase-based steps, checkpoints, and cross-UC traceability. |
| `automated-testing-template` | Feature-level test workflow with Happy Path, Edge Case, and Error test cases per Use Case, including YAML steps and page objects. |
| `code-review-template` | Comprehensive code review report with security assessment, licensing compliance, technology-specific analysis, and actionable feedback. |
| `codebase-analysis-template` | Comprehensive reverse engineering documentation with executive summaries, technical deep-dives, and actionable insights. |
| `cicd-specification-template` | CI/CD specification with CICD-XXX requirements, pipeline stages, security gates, and environment configurations. |
| `component-inventory-template` | UI component catalog extracted from wireframes with type classification, screen usage, and implementation status. |
| `design-analysis-template` | Design review report documenting blockers, high-priority issues, and UX findings with screenshots. |
| `design-model-template` | UML models template including conceptual, component, deployment, data flow diagrams, ERD, and sequence diagrams. |
| `design-reference-template` | UI impact assessment linking user stories to Figma projects, design images, or design system documentation. |
| `design-specification-template` | Context-rich implementation guide with validation loops, architecture goals, and progressive success strategy. |
| `devops-security-review-template` | Security review report with infrastructure posture, IaC analysis, pipeline security, and compliance assessment. |
| `epics-template` | Epic template with summary table, EP-XXX IDs, mapped requirement IDs, priorities, business value, and deliverables. |
| `figma-specification-template` | Figma design specification with UX requirements (UXR-XXX), screen inventory, component library, and design system tokens. |
| `findings-registry-template` | Registry of critical/high code review findings with root cause analysis for historical context and pattern detection. |
| `iac-module-template` | Terraform module documentation with inputs, outputs, resources, dependencies, and usage examples. |
| `infra-specification-template` | Infrastructure specification with INFRA-XXX, SEC-XXX, OPS-XXX, ENV-XXX requirements for cloud deployments. |
| `issue-triage-template` | Bug triage results with root cause analysis, fix implementation tasks, and systematic validation. |
| `project-plan-template` | Project plan with executive summary, scope definition, AI-adjusted effort estimation, team composition, milestones, cost baseline, risk register, and sprint planning bridge. |
| `requirements-template` | Standardized feature requirements with ID formats, use cases, user stories, and acceptance criteria. |
| `sprint-plan-template` | Sprint plan with configuration, epic dependency map, dependency-ordered sprint backlog, sprint goals, critical path analysis, load balance assessment, and coverage report. |
| `task-analysis-template` | Implementation analysis report with traceability matrix, logical findings, and pass/fail verdict. |
| `task-template` | AI-optimized task structure with context-rich details, validation loops, and iterative refinement approach. |
| `test-plan-template` | E2E test plan with test cases for FR, UC, NFR, TR, DR requirements, risk assessment, traceability matrix, and entry/exit criteria. |
| `unit-test-template` | Unit test plan template with user story reference, test coverage strategy, and validation criteria. |
| `user-story-template` | Canonical user story format with acceptance criteria, edge cases, traceability IDs, and INVEST principles. |
| `wireframe-reference-template` | Information architecture documentation with Figma/HTML wireframe references and screen inventory. |

---

## Prompt Execution Hierarchy

### Greenfield Projects (New Development)

```
/create-spec <project-scope.md>
│   Output: spec.md (functional requirements, use cases)
│
├── /design-architecture
│   │   Output: design.md (non-functional, technical, data requirements)
│   │
│   ├── /design-model
│   │   │   Output: models.md (UML diagrams, sequences)
│   │   │
│   │   └── /create-epics
│   │       │   Output: epics.md (epic decomposition, mappings) [includes EP-TECH]
│   │       │
│   │       └── /create-user-stories <EP-XXX>
│   │           │   Output: us_XXX.md (stories, acceptance criteria)
│   │           │
│   │           ├── /plan-development-tasks <us_XXX.md>
│   │           │   │   Output: task_XXX.md (implementation tasks)
│   │           │   │
│   │           │   └── /implement-tasks <task_XXX.md>
│   │           │       │   Output: Source code (added/updated files)
│   │           │       │
│   │           │       ├── /analyze-implementation <task_XXX.md>
│   │           │       │       Output: Console (gap analysis, verdict)
│   │           │       │
│   │           │       ├── /analyze-ux [IF UI impact]
│   │           │       │       Output: ux-analysis.md (accessibility, compliance)
│   │           │       │
│   │           │       ├── /review-code
│   │           │       │       Output: review_<timestamp>.md (findings, recommendations)
│   │           │       │
│   │           │       └── /pull-request
│   │           │               Output: PR (GitHub/Azure DevOps)
│   │           │
│   │           └── /plan-unit-tests <us_XXX>
│   │               │   Output: test_plan_XXX.md (test cases, coverage)
│   │               │
│   │               └── /implement-tasks <test_plan_XXX.md>
│   │                       Output: Source code (added/updated files)
│   │
│   ├── /create-project-plan
│   │   │   Output: project_plan.md (scope, milestones, cost baseline, risk register, team composition)
│   │   │
│   │   └── /create-sprint-plan [requires epics.md, us_*.md]
│   │           Output: sprint_plan.md (dependency-ordered sprints, sprint goals, critical path)
│   │
│   ├── /plan-cloud-infrastructure
│   │   │   Output: .propel/context/devops/infra-spec.md
│   │   │
│   │   └── /create-iac
│   │           Output: .propel/context/iac/<provider>/terraform/
│   │
│   ├── /plan-cicd-pipeline
│   │   │   Output: .propel/context/devops/cicd-spec.md
│   │   │
│   │   └── /create-pipeline-scripts
│   │           Output: .propel/context/pipelines/github-actions/
│   │
│   └── /review-devops-security
│           Output: .propel/context/devops/security-reviews/review_*.md
│
├── /create-figma-spec [IF UI impact]
│   │   Output: figma_spec.md (UX requirements, screens)
│   │   Output: designsystem.md (tokens, typography, colors)
│   │
│   ├── /generate-wireframe
│   │       Output: wireframes/ (HTML wireframes, inventory)
│   │
│   └── /generate-figma
│           Output: Figma artifacts (structures, exports)
│
└── /create-test-plan [--scope full|critical|regression|feature:<name>]
    │   Output: test_plan_[feature].md (test cases, traceability)
    │
    └── /create-automation-test [--type feature|e2e|both]
        │   Output: tw_<feature>.md, e2e_<journey>.md (test workflow specifications)
        │
        └── /generate-playwright-scripts [--type feature|e2e|both]
                Output: test-automation/ (Playwright TypeScript scripts, page objects)
```

### Brownfield Projects (Existing Codebase)

#### Quick Enhancement (Direct to User Stories)

For small enhancements where requirements are clear and no epic decomposition is needed.

```
/analyze-codebase
│   Output: codeanalysis.md (architecture, patterns, debt)
│
├── /design-model [references codeanalysis.md]
│   │   Output: models.md (UML diagrams, sequences)
│   │
│   └── /create-user-stories <enhancement-requirement>
│       │   Output: us_XXX.md (stories, acceptance criteria)
│       │
│       ├── /plan-development-tasks <us_XXX.md>
│       │   │   Output: task_XXX.md (implementation tasks)
│       │   │
│       │   └── /implement-tasks <task_XXX.md>
│       │       │   Output: Source code (added/updated files)
│       │       │
│       │       ├── /analyze-implementation <task_XXX.md>
│       │       │       Output: Console (gap analysis, verdict)
│       │       │
│       │       ├── /analyze-ux [IF UI impact]
│       │       │       Output: ux-analysis.md (accessibility, compliance)
│       │       │
│       │       ├── /review-code
│       │       │       Output: review_<timestamp>.md (findings, recommendations)
│       │       │
│       │       └── /pull-request
│       │               Output: PR (GitHub/Azure DevOps)
│       │
│       └── /plan-unit-tests <us_XXX>
│           │   Output: test_plan_XXX.md (test cases, coverage)
│           │
│           └── /implement-tasks <test_plan_XXX.md>
│                   Output: Source code (added/updated files)
│
└── /create-figma-spec [IF UI impact]
    │   Output: figma_spec.md (UX requirements, screens)
    │   Output: designsystem.md (tokens, typography, colors)
    │
    ├── /generate-wireframe
    │       Output: wireframes/ (HTML wireframes, inventory)
    │
    └── /generate-figma
            Output: Figma artifacts (structures, exports)
```

#### Medium Enhancement (With Epic Decomposition)

For larger enhancements requiring epic breakdown but not full requirements specification.

```
/analyze-codebase
│   Output: codeanalysis.md (architecture, patterns, debt)
│
├── /design-model [references codeanalysis.md]
│   │   Output: models.md (UML diagrams, sequences)
│   │
│   ├── /create-epics <enhancement-feature.md>
│   │   │   Output: epics.md (epic decomposition, mappings) [NO EP-TECH]
│   │   │
│   │   └── /create-user-stories <EP-XXX>
│   │       │   Output: us_XXX.md (stories, acceptance criteria)
│   │       │
│   │       ├── /plan-development-tasks <us_XXX.md>
│   │       │   │   Output: task_XXX.md (implementation tasks)
│   │       │   │
│   │       │   └── /implement-tasks <task_XXX.md>
│   │       │       │   Output: Source code (added/updated files)
│   │       │       │
│   │       │       ├── /analyze-implementation <task_XXX.md>
│   │       │       │       Output: Console (gap analysis, verdict)
│   │       │       │
│   │       │       ├── /analyze-ux [IF UI impact]
│   │       │       │       Output: ux-analysis.md (accessibility, compliance)
│   │       │       │
│   │       │       ├── /review-code
│   │       │       │       Output: review_<timestamp>.md (findings, recommendations)
│   │       │       │
│   │       │       └── /pull-request
│   │       │               Output: PR (GitHub/Azure DevOps)
│   │       │
│   │       └── /plan-unit-tests <us_XXX>
│   │           │   Output: test_plan_XXX.md (test cases, coverage)
│   │           │
│   │           └── /implement-tasks <test_plan_XXX.md>
│   │                   Output: Source code (added/updated files)
│   │
│   ├── /create-sprint-plan [requires epics.md, us_*.md]
│   │       Output: sprint_plan.md (dependency-ordered sprints, sprint goals, critical path)
│   │
│   ├── /plan-cloud-infrastructure
│   │   │   Output: .propel/context/devops/infra-spec.md
│   │   │
│   │   └── /create-iac
│   │           Output: .propel/context/iac/<provider>/terraform/
│   │
│   ├── /plan-cicd-pipeline
│   │   │   Output: .propel/context/devops/cicd-spec.md
│   │   │
│   │   └── /create-pipeline-scripts
│   │           Output: .propel/context/pipelines/github-actions/
│   │
│   └── /review-devops-security
│           Output: .propel/context/devops/security-reviews/review_*.md
│
└── /create-figma-spec [IF UI impact]
    │   Output: figma_spec.md (UX requirements, screens)
    │   Output: designsystem.md (tokens, typography, colors)
    │
    ├── /generate-wireframe
    │       Output: wireframes/ (HTML wireframes, inventory)
    │
    └── /generate-figma
            Output: Figma artifacts (structures, exports)
```

#### Comprehensive Enhancement (Full Requirements Analysis)

For major enhancements requiring complete requirements specification and architecture design.

```
/analyze-codebase
│   Output: codeanalysis.md (architecture, patterns, debt)
│
└── /create-spec <enhancement-scope.md>
    │   Output: spec.md (functional requirements, use cases)
    │
    ├── /design-architecture
    │   │   Output: design.md (non-functional, technical, data requirements)
    │   │
    │   ├── /design-model
    │   │   │   Output: models.md (UML diagrams, sequences)
    │   │   │
    │   │   └── /create-epics
    │   │       │   Output: epics.md (epic decomposition, mappings) [NO EP-TECH]
    │   │       │
    │   │       └── /create-user-stories <EP-XXX>
    │   │           │   Output: us_XXX.md (stories, acceptance criteria)
    │   │           │
    │   │           ├── /plan-development-tasks <us_XXX.md>
    │   │           │   │   Output: task_XXX.md (implementation tasks)
    │   │           │   │
    │   │           │   └── /implement-tasks <task_XXX.md>
    │   │           │       │   Output: Source code (added/updated files)
    │   │           │       │
    │   │           │       ├── /analyze-implementation <task_XXX.md>
    │   │           │       │       Output: Console (gap analysis, verdict)
    │   │           │       │
    │   │           │       ├── /analyze-ux [IF UI impact]
    │   │           │       │       Output: ux-analysis.md (accessibility, compliance)
    │   │           │       │
    │   │           │       ├── /review-code
    │   │           │       │       Output: review_<timestamp>.md (findings, recommendations)
    │   │           │       │
    │   │           │       └── /pull-request
    │   │           │               Output: PR (GitHub/Azure DevOps)
    │   │           │
    │   │           └── /plan-unit-tests <us_XXX>
    │   │               │   Output: test_plan_XXX.md (test cases, coverage)
    │   │               │
    │   │               └── /implement-tasks <test_plan_XXX.md>
    │   │                       Output: Source code (added/updated files)
    │   │
    │   ├── /create-project-plan
    │   │   │   Output: project_plan.md (scope, milestones, cost baseline, risk register, team composition)
    │   │   │
    │   │   └── /create-sprint-plan [requires epics.md, us_*.md]
    │   │           Output: sprint_plan.md (dependency-ordered sprints, sprint goals, critical path)
    │   │
    │   ├── /plan-cloud-infrastructure
    │   │   │   Output: .propel/context/devops/infra-spec.md
    │   │   │
    │   │   └── /create-iac
    │   │           Output: .propel/context/iac/<provider>/terraform/
    │   │
    │   ├── /plan-cicd-pipeline
    │   │   │   Output: .propel/context/devops/cicd-spec.md
    │   │   │
    │   │   └── /create-pipeline-scripts
    │   │           Output: .propel/context/pipelines/github-actions/
    │   │
    │   └── /review-devops-security
    │           Output: .propel/context/devops/security-reviews/review_*.md
    │
    ├── /create-figma-spec [IF UI impact]
    │   │   Output: figma_spec.md (UX requirements, screens)
    │   │   Output: designsystem.md (tokens, typography, colors)
    │   │
    │   ├── /generate-wireframe
    │   │       Output: wireframes/ (HTML wireframes, inventory)
    │   │
    │   └── /generate-figma
    │           Output: Figma artifacts (structures, exports)
    │
    └── /create-test-plan [--scope full|critical|regression|feature:<name>]
        │   Output: test_plan_[feature].md (test cases, traceability)
        │
        └── /create-automation-test [--type feature|e2e|both]
            │   Output: tw_<feature>.md, e2e_<journey>.md (test workflow specifications)
            │
            └── /generate-playwright-scripts [--type feature|e2e|both]
                    Output: test-automation/ (Playwright TypeScript scripts, page objects)
```

### Bug Resolution Track

```
/plan-bug-resolution <bug-report.md>
│   Output: task_XXX.md (root cause, fix tasks)
│
└── /implement-tasks <task_XXX.md>
    │   Output: Source code (bug fixes)
    │
    ├── /analyze-implementation <task_XXX.md>
    │       Output: Console (gap analysis, verdict)
    │
    ├── /analyze-ux [IF UI impact]
    │       Output: ux-analysis.md (accessibility, compliance)
    │
    ├── /review-code
    │       Output: review_<timestamp>.md (findings, recommendations)
    │
    └── /pull-request
            Output: PR (GitHub/Azure DevOps)
```

### Rapid Prototyping Track

```
/build-prototype "<business hypothesis>"
    Output: mvp/ (working prototype)
    Constraint: 80-hour timebox (priority-based scoping if exceeds budget)
```

---

*For detailed prompt documentation, refer to individual prompt files in `.github/prompts/`. For comprehensive instructions details, see files in `.github/instructions/`. For template structures, see files in `.propel/templates/`.*