# Task — task_003_react_frontend_skeleton

## Requirement Reference
- User Story: us_003
- Story Location: .propel/context/tasks/EP-TECH/us_003/us_003.md
- Acceptance Criteria:
    - AC-1: Vite-based React 18 project with App.jsx as root component, index.html, and src/ with component placeholders
    - AC-2: ALL source files use .js/.jsx extensions — zero TypeScript files, no tsconfig.json, no @types packages
    - AC-3: Tailwind CSS v3 installed; tailwind.config.js points to .jsx files; CSS imports @tailwind base/components/utilities
    - AC-4: package.json lists react ^18.x, react-dom ^18.x, vite, @vitejs/plugin-react, tailwindcss v3, postcss, autoprefixer
    - AC-5: App renders basic shell page at http://localhost:5173 with Tailwind styles applied
- Edge Cases:
    - Accidental .ts/.tsx file: Vite config has no TypeScript plugin — unprocessed file surfaces error early
    - Missing postcss.config.js: Tailwind classes not processed; unstyled output during development
    - Missing node_modules: `npm install` from frontend/ installs all deps from package.json

## Design References (Frontend Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **UI Impact** | Yes (frontend scaffold) |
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

## Mobile References (Mobile Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **Mobile Impact** | No |

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Frontend | React | 18.3.x |
| Bundler | Vite | 5.x |
| Styling | Tailwind CSS | v3.x |
| PostCSS | postcss + autoprefixer | latest |
| Language | JavaScript (JSX only) | ES2022 |
| Container | node:20-alpine (Dockerfile already exists) | 20.x |

## Task Overview
Scaffold the complete React 18 + Vite frontend project inside `frontend/`. Create `package.json`, `vite.config.js`, `tailwind.config.js`, `postcss.config.js`, `index.html`, `src/main.jsx`, `src/App.jsx`, `src/index.css`, and a placeholder component under `src/components/`. The Dockerfile already exists from US_001 and requires no changes.

## Dependent Tasks
- Depends on: task_001_infra_docker_compose_setup (Dockerfile exists)
- Downstream: EP-006 UI stories (US_027–US_030, US_031–US_033) all build on this scaffold

## Impacted Components
| Component | Action | Notes |
|-----------|--------|-------|
| `frontend/package.json` | CREATE | React 18, Vite 5, Tailwind v3, postcss, autoprefixer |
| `frontend/vite.config.js` | CREATE | @vitejs/plugin-react, no TypeScript plugin |
| `frontend/tailwind.config.js` | CREATE | Content glob: src/**/*.{js,jsx} |
| `frontend/postcss.config.js` | CREATE | tailwindcss + autoprefixer |
| `frontend/index.html` | CREATE | Root HTML with div#root |
| `frontend/src/main.jsx` | CREATE | React 18 createRoot entry point |
| `frontend/src/App.jsx` | CREATE | Root component with basic Tailwind shell |
| `frontend/src/index.css` | CREATE | @tailwind base/components/utilities |
| `frontend/src/components/Placeholder.jsx` | CREATE | Empty placeholder component for structure |

## Implementation Plan
1. Create `frontend/package.json` with all required deps (AC-4) — plain JS only, no @types
2. Create `frontend/vite.config.js` — @vitejs/plugin-react, define VITE_API_URL env passthrough
3. Create `frontend/index.html` — minimal root HTML with <div id="root">
4. Create `frontend/src/index.css` — three @tailwind directives (AC-3)
5. Create `frontend/tailwind.config.js` — content: ['./index.html', './src/**/*.{js,jsx}'] (AC-3)
6. Create `frontend/postcss.config.js` — tailwindcss + autoprefixer (AC-3)
7. Create `frontend/src/main.jsx` — React 18 createRoot, imports index.css
8. Create `frontend/src/App.jsx` — basic shell with Tailwind classes (AC-1, AC-5)
9. Create `frontend/src/components/Placeholder.jsx` — empty component stub (AC-1)

## Current Project State
```
frontend/
└── Dockerfile    ← EXISTS (US_001)
```

## Expected Changes
| Action | File Path | Description |
|--------|-----------|-------------|
| CREATE | frontend/package.json | All project deps — plain JS only |
| CREATE | frontend/vite.config.js | Vite config with react plugin |
| CREATE | frontend/tailwind.config.js | Tailwind v3 config |
| CREATE | frontend/postcss.config.js | PostCSS config |
| CREATE | frontend/index.html | Root HTML |
| CREATE | frontend/src/main.jsx | React 18 entry point |
| CREATE | frontend/src/App.jsx | Root app component |
| CREATE | frontend/src/index.css | Tailwind CSS directives |
| CREATE | frontend/src/components/Placeholder.jsx | Placeholder component stub |

## Build Commands
```bash
cd frontend
npm install
npm run dev        # dev server on :5173
npm run build      # production build to dist/
npm run preview    # preview production build
```

## Implementation Validation Strategy
- [ ] No .ts or .tsx files exist anywhere under frontend/
- [ ] No tsconfig.json exists in frontend/
- [ ] No @types packages in package.json
- [ ] `npm install` completes without errors
- [ ] `npm run dev` starts Vite dev server on port 5173
- [ ] App renders at http://localhost:5173 with no console errors
- [ ] Tailwind CSS classes apply (e.g. bg-gray-100 visible in rendered output)
- [ ] Unit tests pass

## Implementation Checklist
- [ ] `package.json` created with react ^18, react-dom ^18, vite, @vitejs/plugin-react, tailwindcss ^3, postcss, autoprefixer
- [ ] `vite.config.js` uses `@vitejs/plugin-react` only (no TypeScript plugin)
- [ ] `tailwind.config.js` has content glob covering src/**/*.{js,jsx}
- [ ] `postcss.config.js` includes tailwindcss and autoprefixer
- [ ] `index.html` has `<div id="root">` and loads `src/main.jsx`
- [ ] `src/main.jsx` uses `ReactDOM.createRoot`
- [ ] `src/App.jsx` uses plain JSX with at least one Tailwind class
- [ ] `src/index.css` has all three @tailwind directives
- [ ] `src/components/Placeholder.jsx` exists as a stub component
