# Task - task_001_fe_tailwind_darkmode_shadcn_setup

## Requirement Reference
- User Story: US_027
- Story Location: .propel/context/tasks/EP-006/us_027/us_027.md
- Acceptance Criteria:
    - AC-1: No `.ts`/`.tsx` files; no `tsconfig.json`; no `@types/*` in devDependencies
    - AC-2: `tailwind.config.js` has `darkMode: "class"` and `content` includes `"./src/**/*.{js,jsx}"`
    - AC-3: shadcn/ui CLI run with `--no-typescript`; `components.json` specifies `"tsx": false`; imports resolve via `@/components/ui/`; `vite.config.js` defines `@` alias
- Edge Cases:
    - shadcn/ui version pinned to latest compatible with React 18 if React 19 conflict
    - Dark mode class must target `document.documentElement` (not `document.body`)

## Design References (Frontend Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **UI Impact** | Yes |
| **Figma URL** | N/A |
| **Wireframe Status** | PENDING |
| **Wireframe Type** | N/A |
| **Wireframe Path/URL** | TODO: Provide wireframe when EP-006 design assets are delivered |
| **Screen Spec** | N/A |
| **UXR Requirements** | N/A |
| **Design Tokens** | Tailwind v3 utility classes; dark class strategy on `<html>` |

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Frontend | React | 18.3.x |
| Frontend | Vite | 5.x |
| Frontend | Tailwind CSS | 3.4.x |
| Library | shadcn/ui | latest compatible with React 18 |
| Library | class-variance-authority | ^0.7.x |
| Library | clsx | ^2.x |
| Library | tailwind-merge | ^2.x |
| Library | lucide-react | ^0.x |

## AI References (AI Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **AI Impact** | No |
| **AIR Requirements** | N/A |
| **AI Pattern** | N/A |
| **Prompt Template Path** | N/A |
| **Guardrails Config** | N/A |
| **Model Provider** | N/A |

## Task Overview

Configure Tailwind CSS v3 with the dark-mode class strategy, set up shadcn/ui in JavaScript mode by creating `components.json` and the utility helper (`src/lib/utils.js`), add the `@` path alias to `vite.config.js`, and add all required peer dependencies to `package.json`.

## Dependent Tasks

None.

## Impacted Components

- **MODIFY** `frontend/tailwind.config.js` — add `darkMode: "class"`
- **MODIFY** `frontend/vite.config.js` — add `resolve.alias` for `@` → `src/`
- **MODIFY** `frontend/package.json` — add shadcn/ui peer deps: `class-variance-authority`, `clsx`, `tailwind-merge`, `lucide-react`
- **CREATE** `frontend/components.json` — shadcn/ui configuration with `tsx: false`
- **CREATE** `frontend/src/lib/utils.js` — `cn()` utility using `clsx` + `tailwind-merge`
- **CREATE** `frontend/.env.example` — documents `VITE_API_URL=http://localhost:8000`

## Implementation Plan

1. Add `darkMode: "class"` to `tailwind.config.js`
2. Add `resolve.alias` `{ "@": "/src" }` to `vite.config.js`
3. Add shadcn/ui peer deps to `package.json` dependencies: `class-variance-authority`, `clsx`, `tailwind-merge`, `lucide-react`
4. Create `components.json` with shadcn config (`tsx: false`, `@/` aliases)
5. Create `src/lib/utils.js` with `cn()` helper
6. Create `.env.example` with `VITE_API_URL=http://localhost:8000`

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| MODIFY | `frontend/tailwind.config.js` | Add `darkMode: "class"` |
| MODIFY | `frontend/vite.config.js` | Add `resolve.alias` for `@` → `src` path |
| MODIFY | `frontend/package.json` | Add 4 shadcn/ui peer dep packages |
| CREATE | `frontend/components.json` | shadcn/ui config; `tsx: false` |
| CREATE | `frontend/src/lib/utils.js` | `cn()` utility (clsx + tailwind-merge) |
| CREATE | `frontend/.env.example` | VITE_API_URL documentation |

## Implementation Checklist

- [ ] `tailwind.config.js`: `darkMode: "class"` added at top level
- [ ] `vite.config.js`: `resolve: { alias: { "@": path.resolve(__dirname, "src") } }`
- [ ] `package.json`: `class-variance-authority`, `clsx`, `tailwind-merge`, `lucide-react` in dependencies
- [ ] `components.json`: `"tsx": false`, `"aliases.components": "@/components"`, `"aliases.utils": "@/lib/utils"`
- [ ] `src/lib/utils.js`: exports `cn(...inputs)` using `clsx` and `twMerge`
- [ ] `.env.example`: `VITE_API_URL=http://localhost:8000` documented
