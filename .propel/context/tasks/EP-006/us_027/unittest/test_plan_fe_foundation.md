# Test Plan — task_001_fe_tailwind_darkmode_shadcn_setup + task_002_fe_zustand_query_apiclient

## Requirement Reference
- User Story: US_027
- Tasks: task_001_fe_tailwind_darkmode_shadcn_setup, task_002_fe_zustand_query_apiclient
- AC covered: AC-1, AC-3, AC-4, AC-5, AC-6

## Technology
| Layer | Tool | Version |
|-------|------|---------|
| Test runner | Vitest | 2.1.x |
| DOM | jsdom | 25.x |
| Component testing | @testing-library/react | 16.x |
| Mocking | Vitest `vi.mock`, `vi.fn` | built-in |

## Test Files

| File | Scope |
|------|-------|
| `frontend/src/__tests__/utils.test.js` | `cn()` utility — AC-3 |
| `frontend/src/__tests__/appStore.test.js` | Zustand store — AC-4 |
| `frontend/src/__tests__/client.test.js` | API client — AC-6 |
| `frontend/src/__tests__/main.test.jsx` | QueryClientProvider wrapper — AC-5 |

## Test Cases

### utils.test.js

| ID | Name | Description | Type |
|----|------|-------------|------|
| TS-UT-001 | `test_cn_merges_plain_classes` | `cn('px-4', 'py-2')` → `'px-4 py-2'` | unit |
| TS-UT-002 | `test_cn_handles_conditional_class` | `cn('base', false && 'skip')` → `'base'` | unit |
| TS-UT-003 | `test_cn_resolves_tailwind_conflict` | `cn('px-2', 'px-4')` → `'px-4'` (tailwind-merge wins last) | unit |
| TS-UT-004 | `test_cn_handles_undefined_inputs` | `cn(undefined, 'block')` → `'block'` | unit |

### appStore.test.js

| ID | Name | Description | Type |
|----|------|-------------|------|
| TS-AS-001 | `test_initial_state_shape` | Store initialises with AC-4 shape exactly | unit |
| TS-AS-002 | `test_setMessages_updates_state` | `setMessages([{id:1}])` → `messages` equals `[{id:1}]` | unit |
| TS-AS-003 | `test_setActiveProvider_updates_state` | `setActiveProvider("ollama")` → `activeProvider` equals `"ollama"` | unit |
| TS-AS-004 | `test_setSelectedFolders_updates_state` | `setSelectedFolders(["chest"])` → `selectedFolders` equals `["chest"]` | unit |
| TS-AS-005 | `test_setIngestionProgress_merges` | Calling twice with different keys → both keys present in map | unit |
| TS-AS-006 | `test_setModality_updates_state` | `setModality("text")` → `modality` equals `"text"` | unit |
| TS-AS-007 | `test_store_survives_multiple_updates` | Sequence of updates → state reflects last value per key | unit |

### client.test.js

| ID | Name | Description | Type |
|----|------|-------------|------|
| TS-CL-001 | `test_apiClient_has_correct_baseURL` | `apiClient.defaults.baseURL` equals `VITE_API_URL` fallback | unit |
| TS-CL-002 | `test_createEventSource_returns_EventSource` | Returns an object with `addEventListener`, `close` | unit |
| TS-CL-003 | `test_createEventSource_url_contains_path` | URL includes the path argument | unit |
| TS-CL-004 | `test_createEventSource_attaches_onerror` | `es.onerror` is not null/undefined | unit |

### main.test.jsx

| ID | Name | Description | Type |
|----|------|-------------|------|
| TS-MN-001 | `test_app_renders_inside_query_provider` | `useQuery` inside App does not throw "No QueryClient set" | component |
| TS-MN-002 | `test_queryClient_staleTime_is_zero` | QueryClient default staleTime is 0 | unit |
| TS-MN-003 | `test_queryClient_refetchOnWindowFocus_false` | QueryClient default refetchOnWindowFocus is false | unit |

## Coverage Targets

| Module | Min Coverage |
|--------|-------------|
| `src/lib/utils.js` | 100% |
| `src/store/appStore.js` | 90% |
| `src/api/client.js` | 85% |

## Fixtures Required

- Mock `EventSource` — jsdom does not implement `EventSource`; provide a mock class via `vi.stubGlobal`
- Mock `import.meta.env.VITE_API_URL` — use `vi.stubEnv` or module-level mock
