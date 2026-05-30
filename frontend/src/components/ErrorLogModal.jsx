/**
 * ErrorLogModal.jsx — Scrollable error log overlay for failed ingestion files (US_032, AC-5).
 *
 * Props:
 *   folderName  {string}            Name of the folder whose errors are displayed.
 *   errors      {Array<ErrorEntry>} Full error list; first 100 shown; >100 shows truncation note + download.
 *   onClose     {() => void}        Dismissal callback (Esc, Close button, backdrop click).
 *   triggerRef  {React.RefObject}   Element to return focus to on close.
 *
 * ErrorEntry shape:
 *   { filename: string, reason: string, timestamp: string }  (timestamp = ISO 8601)
 *
 * Accessibility:
 *   - role="dialog" aria-modal="true" aria-labelledby="error-modal-title"
 *   - Focus trap: Tab cycles only within the modal; auto-focuses Close button on mount.
 *   - Returns focus to triggerRef on unmount.
 *   - Esc key + backdrop click + Close button all dismiss the modal.
 *   - Error content rendered as React text nodes — no dangerouslySetInnerHTML (OWASP A03).
 *
 * Download (>100 errors edge case):
 *   Plain-text .txt file via Blob + <a download>; URL is revoked after click.
 */

import React, { useCallback, useEffect, useRef } from 'react';

const MAX_VISIBLE_ERRORS = 100;

/** Format an ISO timestamp to a locale-friendly string. */
function formatTimestamp(ts) {
  try {
    return new Date(ts).toLocaleString();
  } catch {
    return ts;
  }
}

/** Build plain-text content for download. */
function buildErrorText(folderName, errors) {
  const header = `Error log for: ${folderName}\nGenerated: ${new Date().toISOString()}\n\n`;
  const rows = errors
    .map(
      (e, i) =>
        `[${i + 1}] ${e.filename}\n    Reason: ${e.reason}\n    Time:   ${e.timestamp}`,
    )
    .join('\n\n');
  return header + rows;
}

export default function ErrorLogModal({ folderName, errors = [], onClose, triggerRef }) {
  const modalRef = useRef(null);
  const closeButtonRef = useRef(null);

  const visibleErrors = errors.slice(0, MAX_VISIBLE_ERRORS);
  const isTruncated = errors.length > MAX_VISIBLE_ERRORS;

  // ── Auto-focus close button on mount; return focus to trigger on unmount ──
  useEffect(() => {
    closeButtonRef.current?.focus();
    return () => {
      triggerRef?.current?.focus();
    };
  }, [triggerRef]);

  // ── Esc key handler ────────────────────────────────────────────────────────
  useEffect(() => {
    function handleKeyDown(e) {
      if (e.key === 'Escape') onClose();
    }
    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [onClose]);

  // ── Focus trap: Tab / Shift+Tab cycles within modal ───────────────────────
  const handleTabKey = useCallback((e) => {
    if (e.key !== 'Tab' || !modalRef.current) return;
    const focusable = modalRef.current.querySelectorAll(
      'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
    );
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (e.shiftKey) {
      if (document.activeElement === first) {
        e.preventDefault();
        last?.focus();
      }
    } else {
      if (document.activeElement === last) {
        e.preventDefault();
        first?.focus();
      }
    }
  }, []);

  useEffect(() => {
    document.addEventListener('keydown', handleTabKey);
    return () => document.removeEventListener('keydown', handleTabKey);
  }, [handleTabKey]);

  // ── Download handler ───────────────────────────────────────────────────────
  function handleDownload() {
    const text = buildErrorText(folderName, errors);
    const blob = new Blob([text], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${folderName}-errors.txt`;
    a.click();
    // Revoke after a short delay to allow browser to initiate download
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    /* Backdrop */
    <div
      className="fixed inset-0 bg-black/80 z-50 flex items-center justify-center p-4"
      onClick={(e) => {
        // Close only on direct backdrop click (not bubbled from modal content)
        if (e.target === e.currentTarget) onClose();
      }}
    >
      {/* Modal panel */}
      <div
        ref={modalRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="error-modal-title"
        className="
          bg-white dark:bg-gray-900 rounded-xl shadow-2xl
          w-full max-w-2xl max-h-[80vh] flex flex-col
          outline-none
        "
        tabIndex={-1}
      >
        {/* ── Header ──────────────────────────────────────────────────────── */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200 dark:border-gray-700">
          <div>
            <h2
              id="error-modal-title"
              className="text-base font-semibold text-gray-900 dark:text-gray-100"
            >
              Ingestion Errors
            </h2>
            <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
              {/* Folder name as React text — no dangerouslySetInnerHTML (OWASP A03) */}
              {folderName} — {errors.length} {errors.length === 1 ? 'error' : 'errors'}
            </p>
          </div>
          <button
            ref={closeButtonRef}
            type="button"
            onClick={onClose}
            aria-label="Close error log"
            className="
              p-1.5 rounded-md text-gray-500 hover:text-gray-700
              dark:text-gray-400 dark:hover:text-gray-200
              hover:bg-gray-100 dark:hover:bg-gray-800
              focus:outline-none focus:ring-2 focus:ring-blue-400
            "
          >
            {/* × close icon */}
            <svg aria-hidden="true" className="w-5 h-5" viewBox="0 0 20 20" fill="currentColor">
              <path
                fillRule="evenodd"
                d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z"
                clipRule="evenodd"
              />
            </svg>
          </button>
        </div>

        {/* ── Truncation note ──────────────────────────────────────────────── */}
        {isTruncated && (
          <div className="px-6 py-2 bg-amber-50 dark:bg-amber-900/20 border-b border-amber-200 dark:border-amber-800 flex items-center justify-between gap-4">
            <span className="text-xs text-amber-700 dark:text-amber-300">
              Showing {MAX_VISIBLE_ERRORS} of {errors.length} errors
            </span>
            <button
              type="button"
              onClick={handleDownload}
              className="
                text-xs px-3 py-1 rounded border border-amber-400 text-amber-700
                dark:text-amber-300 dark:border-amber-600
                hover:bg-amber-100 dark:hover:bg-amber-800
                focus:outline-none focus:ring-2 focus:ring-blue-400
              "
            >
              Download error log
            </button>
          </div>
        )}

        {/* ── Error list ───────────────────────────────────────────────────── */}
        <div className="overflow-y-auto flex-1 px-6 py-4">
          {visibleErrors.length === 0 ? (
            <p className="text-sm text-gray-400 dark:text-gray-500 italic">No errors logged.</p>
          ) : (
            <ol className="space-y-4">
              {visibleErrors.map((entry, idx) => (
                <li
                  key={idx}
                  className="text-sm border-l-2 border-red-300 dark:border-red-700 pl-3"
                >
                  {/* filename — React text node (OWASP A03) */}
                  <p className="font-medium text-gray-900 dark:text-gray-100 font-mono break-all">
                    {entry.filename}
                  </p>
                  <p className="text-red-600 dark:text-red-400 mt-0.5 break-words">
                    {entry.reason}
                  </p>
                  <p className="text-gray-400 dark:text-gray-500 text-xs mt-0.5">
                    {formatTimestamp(entry.timestamp)}
                  </p>
                </li>
              ))}
            </ol>
          )}
        </div>

        {/* ── Footer ──────────────────────────────────────────────────────── */}
        <div className="px-6 py-3 border-t border-gray-200 dark:border-gray-700 flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="
              px-4 py-2 text-sm font-medium rounded-lg
              bg-gray-100 dark:bg-gray-800
              text-gray-700 dark:text-gray-300
              hover:bg-gray-200 dark:hover:bg-gray-700
              focus:outline-none focus:ring-2 focus:ring-blue-400
            "
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
