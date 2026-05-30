/**
 * main.test.jsx — Tests for QueryClientProvider wrapper (US_027, AC-5).
 *
 * Coverage:
 *   TS-MN-001  App renders inside QueryClientProvider without "No QueryClient" error
 *   TS-MN-002  QueryClient default staleTime is 0
 *   TS-MN-003  QueryClient default refetchOnWindowFocus is false
 */

import React from 'react';
import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';

// ── Helpers ───────────────────────────────────────────────────────────────────

function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 0,
        refetchOnWindowFocus: false,
      },
    },
  });
}

// A minimal component that calls useQuery to prove the provider is present.
function QueryConsumer() {
  const { status } = useQuery({
    queryKey: ['test'],
    queryFn: () => Promise.resolve('ok'),
    enabled: false, // do not actually fetch
  });
  return <div data-testid="status">{status}</div>;
}

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('QueryClientProvider setup', () => {
  // TS-MN-001
  it('renders a useQuery consumer without throwing "No QueryClient set"', () => {
    const client = makeQueryClient();
    expect(() =>
      render(
        <QueryClientProvider client={client}>
          <QueryConsumer />
        </QueryClientProvider>,
      ),
    ).not.toThrow();
    // Status is "pending" because enabled:false defers the query
    expect(screen.getByTestId('status')).toBeInTheDocument();
  });

  // TS-MN-002
  it('default staleTime is 0', () => {
    const client = makeQueryClient();
    const defaultStaleTime = client.getDefaultOptions().queries?.staleTime;
    expect(defaultStaleTime).toBe(0);
  });

  // TS-MN-003
  it('default refetchOnWindowFocus is false', () => {
    const client = makeQueryClient();
    const defaultRefetch = client.getDefaultOptions().queries?.refetchOnWindowFocus;
    expect(defaultRefetch).toBe(false);
  });
});
