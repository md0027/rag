/**
 * ErrorLogModal.test.jsx — Unit tests for ErrorLogModal (US_032, AC-5).
 *
 * Tests:
 *   1.  Renders modal with correct role, aria-modal, and aria-labelledby
 *   2.  Renders one list item per error entry
 *   3.  Each error shows filename, reason, and formatted timestamp
 *   4.  Close button calls onClose
 *   5.  Esc key calls onClose
 *   6.  Backdrop click calls onClose
 *   7.  >100 errors shows "Showing 100 of N errors" truncation note
 *   8.  >100 errors shows "Download error log" button
 *   9.  ≤100 errors does NOT show truncation note
 *  10.  Filenames are rendered as text nodes (not raw HTML) — OWASP A03
 *  11.  Empty errors array shows "No errors logged." message
 */

import React from 'react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import ErrorLogModal from '@/components/ErrorLogModal';

// ── Helpers ───────────────────────────────────────────────────────────────────

function makeError(overrides = {}) {
  return {
    filename: 'scan_01.dcm',
    reason: 'Corrupt header',
    timestamp: '2026-05-29T10:00:00.000Z',
    ...overrides,
  };
}

const DEFAULT_PROPS = {
  folderName: 'Anatomy Notes',
  errors: [makeError()],
  onClose: vi.fn(),
  triggerRef: { current: null },
};

afterEach(() => {
  vi.restoreAllMocks();
});

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('ErrorLogModal', () => {
  it('1. renders modal with correct role, aria-modal, and aria-labelledby', () => {
    render(<ErrorLogModal {...DEFAULT_PROPS} />);
    const modal = screen.getByRole('dialog');
    expect(modal.getAttribute('aria-modal')).toBe('true');
    expect(modal.getAttribute('aria-labelledby')).toBe('error-modal-title');
  });

  it('2. renders one list item per error entry', () => {
    const errors = [makeError(), makeError({ filename: 'scan_02.dcm' })];
    render(<ErrorLogModal {...DEFAULT_PROPS} errors={errors} />);
    const items = screen.getAllByRole('listitem');
    expect(items).toHaveLength(2);
  });

  it('3. each error shows filename, reason, and formatted timestamp', () => {
    const errors = [makeError({ filename: 'mri_brain.dcm', reason: 'Missing slice', timestamp: '2026-05-29T10:00:00.000Z' })];
    render(<ErrorLogModal {...DEFAULT_PROPS} errors={errors} />);
    expect(screen.getByText('mri_brain.dcm')).toBeDefined();
    expect(screen.getByText('Missing slice')).toBeDefined();
    // Timestamp is formatted via toLocaleString — just check it's rendered (non-empty)
    const items = screen.getAllByRole('listitem');
    expect(items[0].textContent).toContain('2026'); // year present in any locale
  });

  it('4. Close button calls onClose', () => {
    const onClose = vi.fn();
    render(<ErrorLogModal {...DEFAULT_PROPS} onClose={onClose} />);
    fireEvent.click(screen.getByRole('button', { name: /close error log/i }));
    expect(onClose).toHaveBeenCalledOnce();
  });

  it('5. Esc key calls onClose', () => {
    const onClose = vi.fn();
    render(<ErrorLogModal {...DEFAULT_PROPS} onClose={onClose} />);
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(onClose).toHaveBeenCalledOnce();
  });

  it('6. backdrop click calls onClose', () => {
    const onClose = vi.fn();
    render(<ErrorLogModal {...DEFAULT_PROPS} onClose={onClose} />);
    // The backdrop is the outermost div (fixed inset-0)
    const backdrop = document.querySelector('.fixed.inset-0');
    // Simulate click where e.target === e.currentTarget (direct backdrop hit)
    fireEvent.click(backdrop, { target: backdrop });
    expect(onClose).toHaveBeenCalledOnce();
  });

  it('7. >100 errors shows truncation note', () => {
    const errors = Array.from({ length: 101 }, (_, i) =>
      makeError({ filename: `file_${i}.dcm` }),
    );
    render(<ErrorLogModal {...DEFAULT_PROPS} errors={errors} />);
    expect(screen.getByText(/Showing 100 of 101 errors/i)).toBeDefined();
  });

  it('8. >100 errors shows "Download error log" button', () => {
    const errors = Array.from({ length: 101 }, (_, i) =>
      makeError({ filename: `file_${i}.dcm` }),
    );
    render(<ErrorLogModal {...DEFAULT_PROPS} errors={errors} />);
    expect(screen.getByRole('button', { name: /download error log/i })).toBeDefined();
  });

  it('9. ≤100 errors does NOT show truncation note', () => {
    const errors = Array.from({ length: 3 }, (_, i) =>
      makeError({ filename: `file_${i}.dcm` }),
    );
    render(<ErrorLogModal {...DEFAULT_PROPS} errors={errors} />);
    expect(screen.queryByText(/Showing \d+ of \d+ errors/i)).toBeNull();
  });

  it('10. filenames rendered as text nodes — no raw HTML (OWASP A03)', () => {
    const xssFilename = '<script>alert("xss")</script>';
    const errors = [makeError({ filename: xssFilename })];
    render(<ErrorLogModal {...DEFAULT_PROPS} errors={errors} />);
    // Text content is escaped: the literal string should appear as text, not as a script tag
    const items = screen.getAllByRole('listitem');
    // innerHTML should NOT contain an executable <script> tag; it should be escaped text
    expect(items[0].innerHTML).not.toContain('<script>');
    // The literal text content (escaped) should be present
    expect(items[0].textContent).toContain('<script>alert("xss")</script>');
  });

  it('11. empty errors array shows "No errors logged." message', () => {
    render(<ErrorLogModal {...DEFAULT_PROPS} errors={[]} />);
    expect(screen.getByText('No errors logged.')).toBeDefined();
  });
});
