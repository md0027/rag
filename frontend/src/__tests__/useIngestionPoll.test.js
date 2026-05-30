/**
 * useIngestionPoll.test.js — Unit tests for useIngestionPoll hook (US_030, AC-4, AC-5).
 *
 * Strategy:
 *   - Wrap `renderHook` in a `QueryClientProvider` with fresh QueryClient per test.
 *   - Spy on `apiClient.get` to control poll responses.
 *   - Use `waitFor` to await async TanStack Query state transitions.
 *
 * Tests:
 *   1. Successful poll updates ingestionProgress in Zustand
 *   2. Successful poll sets pollingError: false
 *   3. Failed poll sets pollingError: true
 *   4. Failed poll retains existing ingestionProgress (stale data preserved)
 *   5. Query is configured with refetchInterval: 2000
 */

import React from 'react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { renderHook, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useIngestionPoll } from '@/hooks/useIngestionPoll';
import { apiClient } from '@/api/client';
import { useAppStore } from '@/store/appStore';

// ── Store reset ───────────────────────────────────────────────────────────────

const initialState = {
  messages: [],
  activeProvider: 'claude',
  selectedFolders: [],
  ingestionProgress: {},
  modality: 'both',
  activeCitation: null,
  activeSources: [],
  pollingError: false,
};

beforeEach(() => {
  useAppStore.setState(initialState);
});

afterEach(() => {
  vi.restoreAllMocks();
});

// ── Wrapper factory: fresh QueryClient per test ───────────────────────────────

function makeWrapper() {
  const qc = new QueryClient({
    defaultOptions: {
      queries: {
        // Disable retries in tests for predictable failure behaviour
        retry: false,
        refetchInterval: false, // don't actually poll — control via spy
      },
    },
  });
  return function Wrapper({ children }) {
    return <QueryClientProvider client={qc}>{children}</QueryClientProvider>;
  };
}

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('useIngestionPoll', () => {
  it('successful poll updates ingestionProgress in Zustand', async () => {
    const mockData = { folder1: { percent: 50, filesDone: 5, filesTotal: 10 } };
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({ data: mockData });

    renderHook(() => useIngestionPoll(), { wrapper: makeWrapper() });

    await waitFor(() => {
      const { ingestionProgress } = useAppStore.getState();
      expect(ingestionProgress).toMatchObject(mockData);
    });
  });

  it('successful poll sets pollingError to false', async () => {
    // Pre-set a polling error
    useAppStore.setState({ pollingError: true });
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({ data: {} });

    renderHook(() => useIngestionPoll(), { wrapper: makeWrapper() });

    await waitFor(() => {
      expect(useAppStore.getState().pollingError).toBe(false);
    });
  });

  it('failed poll sets pollingError to true', async () => {
    vi.spyOn(apiClient, 'get').mockRejectedValueOnce(new Error('503 Service Unavailable'));

    renderHook(() => useIngestionPoll(), { wrapper: makeWrapper() });

    await waitFor(() => {
      expect(useAppStore.getState().pollingError).toBe(true);
    });
  });

  it('failed poll retains existing ingestionProgress (stale data preserved)', async () => {
    const existingProgress = { folder1: { percent: 80, filesDone: 8, filesTotal: 10 } };
    useAppStore.setState({ ingestionProgress: existingProgress });

    vi.spyOn(apiClient, 'get').mockRejectedValueOnce(new Error('503'));

    renderHook(() => useIngestionPoll(), { wrapper: makeWrapper() });

    await waitFor(() => {
      expect(useAppStore.getState().pollingError).toBe(true);
    });

    // ingestionProgress must still contain the pre-existing stale data
    expect(useAppStore.getState().ingestionProgress).toMatchObject(existingProgress);
  });

  it('query is configured with refetchInterval 2000', async () => {
    // Verify the hook passes refetchInterval: 2000 by inspecting what apiClient.get
    // is called with over time using fake timers.
    vi.useFakeTimers();
    const getSpy = vi
      .spyOn(apiClient, 'get')
      .mockResolvedValue({ data: {} });

    // Use a QueryClient that allows refetchInterval
    const qc = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const wrapper = ({ children }) => (
      <QueryClientProvider client={qc}>{children}</QueryClientProvider>
    );

    renderHook(() => useIngestionPoll(), { wrapper });

    // Initial fetch
    await vi.runAllTimersAsync();
    expect(getSpy).toHaveBeenCalledTimes(1);

    // Advance 2 seconds → second poll
    await vi.advanceTimersByTimeAsync(2000);
    expect(getSpy).toHaveBeenCalledTimes(2);

    vi.useRealTimers();
  });
});
