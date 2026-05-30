# Task - task_002_fe_zustand_query_apiclient

## Requirement Reference
- User Story: US_027
- Story Location: .propel/context/tasks/EP-006/us_027/us_027.md
- Acceptance Criteria:
    - AC-4: `src/store/appStore.js` exports `useAppStore()` with state `{ messages: [], activeProvider: "claude", selectedFolders: [], ingestionProgress: {}, modality: "both" }` and setter actions
    - AC-5: `main.jsx` wraps `<App />` with `<QueryClientProvider>`; `staleTime: 0`, `refetchOnWindowFocus: false`; no "No QueryClient set" errors
    - AC-6: `src/api/client.js` exports axios instance with `baseURL: VITE_API_URL || "http://localhost:8000"` and `createEventSource(path)` returning native `EventSource` with `onerror` logging
- Edge Cases:
    - `VITE_API_URL` not set → defaults to `http://localhost:8000` (no runtime error)
    - Zustand store defined outside React components → survives Vite HMR cycles
    - EventSource CORS failure → `onerror` logs `"EventSource connection failed: check backend CORS"`

## Design References (Frontend Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **UI Impact** | Yes |
| **Figma URL** | N/A |
| **Wireframe Status** | PENDING |
| **Wireframe Type** | N/A |
| **Wireframe Path/URL** | TODO: Provide wireframe when EP-006 design assets are delivered |
| **Screen Spec** | N/A |
| **UXR Requirements** | All interactive elements must have visible focus rings |
| **Design Tokens** | N/A |

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Frontend | React | 18.3.x |
| Frontend | Vite | 5.x |
| Library | Zustand | ^5.x |
| Library | @tanstack/react-query | ^5.x |
| Library | axios | ^1.x |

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

Create the Zustand global store (`src/store/appStore.js`), update `main.jsx` to wrap the app with `QueryClientProvider`, create the API client module (`src/api/client.js`), and add `zustand`, `@tanstack/react-query`, and `axios` to `package.json`.

## Dependent Tasks

- `task_001_fe_tailwind_darkmode_shadcn_setup` — `package.json` must be updated before this task (avoid conflicts on the same file)

## Impacted Components

- **MODIFY** `frontend/package.json` — add `zustand`, `@tanstack/react-query`, `axios`
- **MODIFY** `frontend/src/main.jsx` — wrap with `QueryClientProvider`
- **CREATE** `frontend/src/store/appStore.js` — Zustand store with initial state and setters
- **CREATE** `frontend/src/api/client.js` — axios instance + `createEventSource()`

## Implementation Plan

1. Add `zustand`, `@tanstack/react-query`, `axios` to `package.json` dependencies
2. Create `src/store/appStore.js` using `create` from zustand
3. Update `src/main.jsx` to import `QueryClient`, `QueryClientProvider` and wrap `<App />`
4. Create `src/api/client.js` with axios instance + `createEventSource` function

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| MODIFY | `frontend/package.json` | Add zustand, @tanstack/react-query, axios |
| MODIFY | `frontend/src/main.jsx` | Wrap App with QueryClientProvider |
| CREATE | `frontend/src/store/appStore.js` | Zustand global store |
| CREATE | `frontend/src/api/client.js` | axios + EventSource API client |

## Implementation Checklist

- [ ] `package.json`: `zustand ^5`, `@tanstack/react-query ^5`, `axios ^1` in dependencies
- [ ] `appStore.js`: initial state shape matches AC-4 exactly
- [ ] `appStore.js`: five setter actions: `setMessages`, `setActiveProvider`, `setSelectedFolders`, `setIngestionProgress`, `setModality`
- [ ] `main.jsx`: `QueryClient` with `defaultOptions: { queries: { staleTime: 0, refetchOnWindowFocus: false } }`
- [ ] `client.js`: axios `baseURL` uses `import.meta.env.VITE_API_URL || "http://localhost:8000"`
- [ ] `client.js`: `createEventSource(path)` returns `EventSource`; attaches `onerror` handler with CORS log message
