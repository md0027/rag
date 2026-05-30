# Task - task_002_fe_ingestion_poll

## Requirement Reference
- User Story: US_030
- Story Location: .propel/context/tasks/EP-006/us_030/us_030.md
- Acceptance Criteria:
    - AC-4: `useQuery` polling `GET /ingest/status` with `refetchInterval: 2000`; each success updates Zustand `ingestionProgress`
    - AC-5: `pollingError: false` in store; `true` after exhausted retries; cleared on next success; stale data retained on error
- Edge Cases:
    - 503 → TanStack Query retries (default 3); after exhaustion `pollingError: true`
    - Empty `{}` response → `ingestionProgress: {}` (no crash)
    - Polling continues regardless of chat activity

## Design References (Frontend Tasks Only)
| Reference Type | Value |
|----------------|-------|
| **UI Impact** | No |

## Applicable Technology Stack
| Layer | Technology | Version |
|-------|------------|---------|
| Frontend | React | 18.3.x |
| Library | @tanstack/react-query | ^5.x |
| Library | Zustand | ^5.x |
| Library | axios | ^1.x |

## Task Overview

Add `pollingError` state to Zustand, create `useIngestionPoll.js` custom hook, call it in `App.jsx`.

## Dependent Tasks

None.

## Impacted Components

- **MODIFY** `frontend/src/store/appStore.js` — add `pollingError: false` + `setPollingError`
- **CREATE** `frontend/src/hooks/useIngestionPoll.js` — TanStack Query polling hook
- **MODIFY** `frontend/src/App.jsx` — invoke `useIngestionPoll()`

## Expected Changes

| Action | File Path | Description |
|--------|-----------|-------------|
| MODIFY | `frontend/src/store/appStore.js` | `pollingError: false` + `setPollingError` |
| CREATE | `frontend/src/hooks/useIngestionPoll.js` | `useQuery` polling hook with onSuccess/onError Zustand dispatch |
| MODIFY | `frontend/src/App.jsx` | Call `useIngestionPoll()` at mount |

## Implementation Checklist

- [ ] `appStore.js`: `pollingError: false` in initial state
- [ ] `appStore.js`: `setPollingError: (flag) => set({ pollingError: flag })`
- [ ] `useIngestionPoll.js`: `useQuery({ queryKey: ['ingestStatus'], queryFn: () => apiClient.get('/ingest/status').then(r => r.data), refetchInterval: 2000 })`
- [ ] `useIngestionPoll.js`: on success → `setIngestionProgress(data)` + `setPollingError(false)`
- [ ] `useIngestionPoll.js`: on error → `setPollingError(true)` (retain existing `ingestionProgress`)
- [ ] `App.jsx`: `useIngestionPoll()` called at top of component
