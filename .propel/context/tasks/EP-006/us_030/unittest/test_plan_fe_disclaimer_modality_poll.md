# Test Plan — Frontend DisclaimerBanner, ModalityFilter & useIngestionPoll (US_030)

## Test Files

| File | Component Under Test |
|------|---------------------|
| `frontend/src/__tests__/DisclaimerBanner.test.jsx` | `DisclaimerBanner` |
| `frontend/src/__tests__/ModalityFilter.test.jsx` | `ModalityFilter` |
| `frontend/src/__tests__/useIngestionPoll.test.js` | `useIngestionPoll` hook |

---

## `DisclaimerBanner.test.jsx`

| # | Test | Assertion |
|---|------|-----------|
| 1 | Renders exact disclaimer text verbatim (AC-6) | `getByText("For personal study only. Not a clinical diagnostic tool.")` |
| 2 | Has `role="banner"` | `getByRole('banner')` present |
| 3 | Has `aria-live="off"` | attribute value assertion |
| 4 | No close/dismiss button rendered (AC-3) | `queryByRole('button')` returns null |
| 5 | Warning icon rendered as decorative (`aria-hidden`) | icon element has `aria-hidden="true"` |
| 6 | Banner contains amber Tailwind class | `bg-amber-50` in element className |

---

## `ModalityFilter.test.jsx`

| # | Test | Assertion |
|---|------|-----------|
| 1 | Renders three options: "Text only", "Images only", "Both" | all three labels visible |
| 2 | "Both" is active by default (initial Zustand `modality: "both"`) | `aria-checked="true"` on "Both" button |
| 3 | Clicking "Text only" sets `modality: "text"` in Zustand | store state updated |
| 4 | Clicking "Images only" sets `modality: "images"` in Zustand | store state updated |
| 5 | Clicking "Both" sets `modality: "both"` in Zustand | store state updated |
| 6 | Active button has `bg-blue-600` class | className assertion |
| 7 | Inactive buttons do NOT have `bg-blue-600` class | className assertion for other buttons |
| 8 | Container has `role="radiogroup"` and `aria-label="Retrieval modality"` | attribute assertions |
| 9 | Each button has `role="radio"` | all three have role="radio" |

---

## `useIngestionPoll.test.js`

| # | Test | Assertion |
|---|------|-----------|
| 1 | Successful poll updates `ingestionProgress` in Zustand | store value matches mock response |
| 2 | Successful poll sets `pollingError: false` | store flag cleared |
| 3 | Failed poll sets `pollingError: true` | store flag set after query error |
| 4 | Failed poll retains existing `ingestionProgress` (stale data preserved) | store progress unchanged |
| 5 | `refetchInterval` is 2000ms | query options assertion or mock timer |

---

## Tooling Notes

- `DisclaimerBanner` and `ModalityFilter`: standard `@testing-library/react` render
- Zustand store reset in `beforeEach` via `useAppStore.setState(initialState)`
- `useIngestionPoll`: use `renderHook` from `@testing-library/react` with a wrapper providing `QueryClientProvider`
- Mock `apiClient.get` via `vi.spyOn(apiClient, 'get')` for poll tests
- `vi.useFakeTimers()` for polling interval assertions if needed; `waitFor` for async query resolution
