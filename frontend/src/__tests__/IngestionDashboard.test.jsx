/**
 * IngestionDashboard.test.jsx — Unit tests for IngestionDashboard (US_032, AC-1–AC-6).
 *
 * Tests:
 *   1.  Empty state renders AC-6 message when ingestionProgress is empty
 *   2.  Renders a row for each entry in ingestionProgress
 *   3.  Progress bar reflects percent value via style.width
 *   4.  Progress bar has correct ARIA attributes
 *   5.  ETA line shows file count and ETA in minutes
 *   6.  ETA shows "Paused" when status is Paused
 *   7.  ETA shows "Complete" when status is Indexed
 *   8.  Pause button calls apiClient.patch with action:"pause" (AC-3)
 *   9.  Resume button calls apiClient.patch with action:"resume" (AC-4)
 *  10.  Pause/Resume button is disabled while API call is pending
 *  11.  Pause failure shows error toast with role="alert"
 *  12.  Completed row shows ✓ checkmark and no Pause/Resume button
 *  13.  Error badge click opens ErrorLogModal (AC-5)
 */

import React from 'react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import IngestionDashboard from '@/components/IngestionDashboard';
import { useAppStore } from '@/store/appStore';

// ── Module mocks ──────────────────────────────────────────────────────────────

vi.mock('@/api/client', () => ({
  apiClient: { patch: vi.fn() },
}));

// ErrorLogModal is a real import; no need to mock it for AC-5 open test.
// (It renders in the same jsdom document.)

// ── Store reset ───────────────────────────────────────────────────────────────

const INITIAL_STATE = {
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
  useAppStore.setState({ ...INITIAL_STATE });
});

afterEach(() => {
  vi.restoreAllMocks();
});

// ── Helpers ───────────────────────────────────────────────────────────────────

function makeEntry(overrides = {}) {
  return {
    percent: 50,
    filesDone: 5,
    filesTotal: 10,
    status: 'Indexing',
    eta_seconds: 120,
    errors: [],
    ...overrides,
  };
}

function setProgress(map) {
  useAppStore.setState({ ingestionProgress: map });
}

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('IngestionDashboard', () => {
  it('1. empty state renders AC-6 message when ingestionProgress is empty', () => {
    render(<IngestionDashboard />);
    expect(screen.getByText(/No ingestion in progress/i)).toBeDefined();
  });

  it('2. renders a row for each entry in ingestionProgress', () => {
    setProgress({
      'Anatomy Notes': makeEntry(),
      'Radiology 101': makeEntry(),
    });
    render(<IngestionDashboard />);
    expect(screen.getByText('Anatomy Notes')).toBeDefined();
    expect(screen.getByText('Radiology 101')).toBeDefined();
  });

  it('3. progress bar fill width reflects percent value', () => {
    setProgress({ 'CT Scans': makeEntry({ percent: 65 }) });
    render(<IngestionDashboard />);
    // The inner fill div has style.width set to "65%"
    const bar = document.querySelector('[role="progressbar"] div');
    expect(bar.style.width).toBe('65%');
  });

  it('4. progress bar has correct ARIA attributes', () => {
    setProgress({ 'MRI Data': makeEntry({ percent: 40 }) });
    render(<IngestionDashboard />);
    const progressbar = screen.getByRole('progressbar');
    expect(progressbar.getAttribute('aria-valuenow')).toBe('40');
    expect(progressbar.getAttribute('aria-valuemin')).toBe('0');
    expect(progressbar.getAttribute('aria-valuemax')).toBe('100');
  });

  it('5. ETA line shows file count and ETA in minutes', () => {
    setProgress({
      'Test Folder': makeEntry({ filesDone: 3, filesTotal: 10, eta_seconds: 120 }),
    });
    render(<IngestionDashboard />);
    expect(screen.getByText(/3 \/ 10 files/i)).toBeDefined();
    expect(screen.getByText('2 min')).toBeDefined();
  });

  it('6. ETA shows "Paused" when status is Paused', () => {
    setProgress({ 'Paused Folder': makeEntry({ status: 'Paused', eta_seconds: 60 }) });
    render(<IngestionDashboard />);
    expect(screen.getByText('Paused')).toBeDefined();
  });

  it('7. ETA shows "Complete" when status is Indexed', () => {
    setProgress({ 'Done Folder': makeEntry({ status: 'Indexed', percent: 100 }) });
    render(<IngestionDashboard />);
    expect(screen.getByText('Complete')).toBeDefined();
  });

  it('8. Pause button calls apiClient.patch with action "pause"', async () => {
    const { apiClient } = await import('@/api/client');
    apiClient.patch.mockResolvedValueOnce({});
    setProgress({ 'Active Folder': makeEntry({ status: 'Indexing', percent: 30 }) });
    render(<IngestionDashboard />);

    fireEvent.click(screen.getByRole('button', { name: /pause ingestion for Active Folder/i }));

    await waitFor(() => {
      expect(apiClient.patch).toHaveBeenCalledWith('/ingest/folder', {
        folder: 'Active Folder',
        action: 'pause',
      });
    });
  });

  it('9. Resume button calls apiClient.patch with action "resume"', async () => {
    const { apiClient } = await import('@/api/client');
    apiClient.patch.mockResolvedValueOnce({});
    setProgress({ 'Paused Folder': makeEntry({ status: 'Paused', percent: 30 }) });
    render(<IngestionDashboard />);

    fireEvent.click(screen.getByRole('button', { name: /resume ingestion for Paused Folder/i }));

    await waitFor(() => {
      expect(apiClient.patch).toHaveBeenCalledWith('/ingest/folder', {
        folder: 'Paused Folder',
        action: 'resume',
      });
    });
  });

  it('10. Pause/Resume button is disabled while API call is pending', async () => {
    const { apiClient } = await import('@/api/client');
    // Never-resolving promise — keeps button in pending state
    apiClient.patch.mockReturnValue(new Promise(() => {}));
    setProgress({ 'Slow Folder': makeEntry({ status: 'Indexing', percent: 10 }) });
    render(<IngestionDashboard />);

    const btn = screen.getByRole('button', { name: /pause ingestion for Slow Folder/i });
    fireEvent.click(btn);

    await waitFor(() => {
      expect(btn.disabled).toBe(true);
    });
  });

  it('11. Pause failure shows error toast with role="alert"', async () => {
    const { apiClient } = await import('@/api/client');
    apiClient.patch.mockRejectedValueOnce(new Error('network error'));
    setProgress({ 'Error Folder': makeEntry({ status: 'Indexing', percent: 10 }) });
    render(<IngestionDashboard />);

    fireEvent.click(screen.getByRole('button', { name: /pause ingestion for Error Folder/i }));

    await waitFor(() => {
      const toast = screen.getByRole('alert');
      expect(toast.textContent).toMatch(/could not pause/i);
    });
  });

  it('12. Completed row shows ✓ and no Pause/Resume button', () => {
    setProgress({ 'Done Folder': makeEntry({ status: 'Indexed', percent: 100 }) });
    render(<IngestionDashboard />);

    expect(screen.getByLabelText('Ingestion complete')).toBeDefined();
    expect(screen.queryByRole('button', { name: /pause ingestion/i })).toBeNull();
    expect(screen.queryByRole('button', { name: /resume ingestion/i })).toBeNull();
  });

  it('13. error badge click opens ErrorLogModal (AC-5)', () => {
    setProgress({
      'Error Folder': makeEntry({
        status: 'Error',
        errors: [
          { filename: 'bad.dcm', reason: 'Corrupt', timestamp: '2026-05-29T10:00:00Z' },
        ],
      }),
    });
    render(<IngestionDashboard />);

    fireEvent.click(
      screen.getByRole('button', { name: /1 ingestion error — click to view/i }),
    );

    expect(screen.getByRole('dialog')).toBeDefined();
    expect(screen.getByText('bad.dcm')).toBeDefined();
  });
});
