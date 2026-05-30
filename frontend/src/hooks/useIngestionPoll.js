/**
 * useIngestionPoll.js — TanStack Query polling hook for GET /ingest/status (US_030, AC-4, AC-5).
 *
 * Polls the backend every 2 seconds and writes results to the Zustand store:
 *   - On success: updates `ingestionProgress` with the full status map and clears `pollingError`.
 *   - On error: sets `pollingError: true` while retaining the last known `ingestionProgress`
 *     (stale data is preserved — not cleared).
 *
 * TanStack Query default retry behaviour (3 retries with exponential back-off) applies before
 * the `onError` path is triggered (AC-5 edge case: 503 → retries exhausted → pollingError true).
 *
 * Usage:
 *   // Call once at the App root — polling begins on mount, pauses when tab is hidden
 *   // (refetchOnWindowFocus is false per QueryClient config in main.jsx, US_027).
 *   useIngestionPoll();
 */

import { useQuery, keepPreviousData } from '@tanstack/react-query';
import { useEffect } from 'react';
import { apiClient } from '@/api/client';
import { useAppStore } from '@/store/appStore';

export function useIngestionPoll() {
  const setIngestionProgress = useAppStore((state) => state.setIngestionProgress);
  const setPollingError = useAppStore((state) => state.setPollingError);

  const { data, isError } = useQuery({
    queryKey: ['ingestStatus'],
    queryFn: () => apiClient.get('/ingest/status').then((r) => r.data),
    refetchInterval: 2000,
    // Retain stale data in the cache on error — v5 API (keepPreviousData removed in TQ v5)
    placeholderData: keepPreviousData,
  });

  // On successful data fetch: update progress map + clear error flag (AC-4, AC-5)
  useEffect(() => {
    if (data !== undefined) {
      setIngestionProgress(data);
      setPollingError(false);
    }
  }, [data, setIngestionProgress, setPollingError]);

  // On error (after retries exhausted): set pollingError flag; retain stale data (AC-5)
  useEffect(() => {
    if (isError) {
      setPollingError(true);
    }
  }, [isError, setPollingError]);
}
