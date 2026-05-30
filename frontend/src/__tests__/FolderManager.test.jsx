/**
 * FolderManager.test.jsx — Unit tests for FolderManager (US_031, AC-1, AC-2, AC-5, AC-6).
 *
 * Strategy:
 *   - Mock `apiClient.get` to control query responses.
 *   - Wrap renders in a fresh `QueryClientProvider` (retry: false) per test.
 *   - Use `waitFor` to await async TanStack Query state transitions.
 *
 * Tests:
 *   1.  Shows loading skeleton (animate-pulse + aria-busy) while query is loading
 *   2.  Shows error banner (role="alert") when query fails
 *   3.  Shows empty state message when folders is empty
 *   4.  "Register Folder" button is disabled in empty state
 *   5.  Renders a card for each folder returned
 *   6.  FolderCard shows name, status badge, and file count
 *   7.  Error folder card has border-l-4 border-red-500 class
 *   8.  Error badge title attr equals first error message
 *   9.  Long path is displayed with middle ellipsis; full path in title attr
 *  10.  Indexing status badge has animate-pulse class
 *  11.  >50 folders renders "Showing all N folders" note
 *  12.  formatSize renders human-readable MB and GB values
 */

import React from 'react';
import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import FolderManager from '@/components/FolderManager';
import { apiClient } from '@/api/client';

// ── Module mock ───────────────────────────────────────────────────────────────

vi.mock('@/api/client', () => ({
  apiClient: { get: vi.fn() },
}));

afterEach(() => {
  vi.restoreAllMocks();
});

// ── Wrapper factory: fresh QueryClient per test (no retries, no auto-refetch) ─

function makeWrapper() {
  const qc = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        refetchInterval: false,
        gcTime: 0,
      },
    },
  });
  return function Wrapper({ children }) {
    return <QueryClientProvider client={qc}>{children}</QueryClientProvider>;
  };
}

function renderFolderManager() {
  return render(<FolderManager />, { wrapper: makeWrapper() });
}

// ── Folder fixtures ───────────────────────────────────────────────────────────

function makeFolder(overrides = {}) {
  return {
    name: 'Anatomy Notes',
    path: '/data/anatomy',
    file_count: 5,
    size_bytes: 1_500_000,
    status: 'Indexed',
    ...overrides,
  };
}

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('FolderManager', () => {
  it('1. shows loading skeleton while query is loading', () => {
    // Never-resolving promise → keeps query in loading state
    vi.spyOn(apiClient, 'get').mockReturnValue(new Promise(() => {}));
    renderFolderManager();

    // aria-busy container
    const busyContainer = screen.getByLabelText('Loading folders…');
    expect(busyContainer.getAttribute('aria-busy')).toBe('true');

    // At least one skeleton card
    const pulsingCards = busyContainer.querySelectorAll('.animate-pulse');
    expect(pulsingCards.length).toBeGreaterThan(0);
  });

  it('2. shows error banner when query fails', async () => {
    vi.spyOn(apiClient, 'get').mockRejectedValueOnce(new Error('network error'));
    renderFolderManager();

    await waitFor(() => {
      const alert = screen.getByRole('alert');
      expect(alert).toBeDefined();
      expect(alert.textContent).toMatch(/unable to load folders/i);
    });
  });

  it('3. shows empty state message when folders is empty', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({ data: { folders: [] } });
    renderFolderManager();

    await waitFor(() => {
      expect(screen.getByText(/No folders registered/i)).toBeDefined();
    });
  });

  it('4. "Register Folder" button is disabled in empty state', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({ data: { folders: [] } });
    renderFolderManager();

    await waitFor(() => {
      const btn = screen.getByRole('button', { name: /register folder/i });
      expect(btn.disabled).toBe(true);
    });
  });

  it('5. renders a card for each folder returned', async () => {
    const folders = [
      makeFolder({ name: 'Anatomy Notes', path: '/data/anatomy' }),
      makeFolder({ name: 'Radiology 101', path: '/data/rad101' }),
      makeFolder({ name: 'CT Reference', path: '/data/ct', status: 'Pending' }),
    ];
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({ data: { folders } });
    renderFolderManager();

    await waitFor(() => {
      expect(screen.getByText('Anatomy Notes')).toBeDefined();
      expect(screen.getByText('Radiology 101')).toBeDefined();
      expect(screen.getByText('CT Reference')).toBeDefined();
    });
  });

  it('6. FolderCard shows name, status badge, and file count', async () => {
    const folder = makeFolder({ name: 'Brain MRI', file_count: 12, status: 'Indexed' });
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({ data: { folders: [folder] } });
    renderFolderManager();

    await waitFor(() => {
      expect(screen.getByText('Brain MRI')).toBeDefined();
      expect(screen.getByText('Indexed')).toBeDefined();
      expect(screen.getByText(/12 files indexed/i)).toBeDefined();
    });
  });

  it('7. Error folder card has border-l-4 and border-red-500 class', async () => {
    const folder = makeFolder({
      name: 'Broken Folder',
      status: 'Error',
      errors: ['Scan failed at step 2'],
    });
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({ data: { folders: [folder] } });
    renderFolderManager();

    await waitFor(() => screen.getByText('Broken Folder'));
    const nameEl = screen.getByText('Broken Folder');
    const card = nameEl.closest('[tabindex="0"]');
    expect(card.className).toContain('border-l-4');
    expect(card.className).toContain('border-red-500');
  });

  it('8. Error badge title attr equals the first error message', async () => {
    const folder = makeFolder({
      name: 'Error Folder',
      status: 'Error',
      errors: ['Index timeout', 'Retry limit exceeded'],
    });
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({ data: { folders: [folder] } });
    renderFolderManager();

    await waitFor(() => screen.getByText('Error'));
    const badge = screen.getByText('Error');
    expect(badge.title).toBe('Index timeout');
  });

  it('9. long path displayed with middle ellipsis; full path in title attr', async () => {
    // 62-char path → truncated to 39 chars (19 + ellipsis + 19)
    const longPath = '/radiology/studies/chest/ct-scans/patient_data/sessions/weekly';
    const folder = makeFolder({ name: 'Long Path Folder', path: longPath });
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({ data: { folders: [folder] } });
    renderFolderManager();

    await waitFor(() => screen.getByText('Long Path Folder'));
    const pathEl = screen.getByTitle(longPath);
    expect(pathEl).toBeDefined();
    expect(pathEl.textContent).toContain('\u2026'); // U+2026 middle ellipsis
    expect(pathEl.textContent.length).toBeLessThanOrEqual(40);
  });

  it('10. Indexing status badge has animate-pulse class', async () => {
    const folder = makeFolder({ name: 'Active Import', status: 'Indexing' });
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({ data: { folders: [folder] } });
    renderFolderManager();

    await waitFor(() => screen.getByText('Indexing'));
    const badge = screen.getByText('Indexing');
    expect(badge.className).toContain('animate-pulse');
  });

  it('11. >50 folders renders "Showing all N folders" note', async () => {
    const folders = Array.from({ length: 51 }, (_, i) =>
      makeFolder({ name: `folder-${i}`, path: `/data/folder-${i}` }),
    );
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({ data: { folders } });
    renderFolderManager();

    await waitFor(() => {
      expect(screen.getByText(/Showing all 51 folders/i)).toBeDefined();
    });
  });

  it('12. formatSize renders human-readable MB and GB values', async () => {
    const folders = [
      makeFolder({ name: 'Small (MB)', path: '/a', size_bytes: 1_500_000 }), // 1.5 MB
      makeFolder({ name: 'Large (GB)', path: '/b', size_bytes: 2_000_000_000 }), // 2.00 GB
    ];
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({ data: { folders } });
    renderFolderManager();

    await waitFor(() => {
      expect(screen.getByText('1.5 MB')).toBeDefined();
      expect(screen.getByText('2.00 GB')).toBeDefined();
    });
  });
});
