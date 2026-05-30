/**
 * IngestionDashboard.jsx — Per-folder ingestion progress with Pause/Resume & error log (US_032).
 *
 * Reads from Zustand `ingestionProgress` (map of folderName → ProgressEntry) which is updated
 * every 2 s by `useIngestionPoll` (US_030, AC-2).
 *
 * ProgressEntry shape (from GET /ingest/status, provided by EP-008/US_035):
 *   {
 *     percent:    number,           // 0–100
 *     filesDone:  number,
 *     filesTotal: number,
 *     status:     "Indexing" | "Indexed" | "Paused" | "Pending" | "Error",
 *     eta_seconds: number,          // 0 when complete
 *     errors:     Array<{ filename, reason, timestamp }>  // failed files
 *   }
 *
 * AC coverage:
 *   AC-1  Per-folder progress bar + "N / M files — ETA X" line.
 *   AC-2  Re-renders on Zustand update; CSS transition-all for smooth bar animation.
 *   AC-3  Pause → PATCH /ingest/folder { folder, action:"pause" }.
 *   AC-4  Resume → PATCH /ingest/folder { folder, action:"resume" }.
 *   AC-5  Error badge → ErrorLogModal overlay.
 *   AC-6  Empty state when ingestionProgress is {}.
 *
 * Edge cases:
 *   - Completed folder (Indexed / percent 100): bar at 100%, ETA "Complete", Pause btn replaced by ✓.
 *   - Pause/resume failure: transient 3 s toast; button state unchanged.
 *   - ETA > 60 min: "Xh Ymin"; > 24 h: ">24h".
 *   - Stalled (Indexing + 0% > 30 s): "Stalled" badge in orange.
 *   - Double-click guard: button disabled for 1 s after click (restored on API response).
 *
 * Security:
 *   - Folder names, filenames, error messages rendered as React text nodes — never
 *     dangerouslySetInnerHTML (OWASP A03).
 */

import React, {
  useCallback,
  useEffect,
  useRef,
  useState,
} from 'react';
import { useAppStore } from '@/store/appStore';
import { apiClient } from '@/api/client';
import ErrorLogModal from './ErrorLogModal';

// ── ETA formatting ────────────────────────────────────────────────────────────

/**
 * Convert seconds to a human-readable ETA string.
 * @param {number} seconds
 * @returns {string}
 */
function formatEta(seconds) {
  if (seconds == null || seconds < 0) return '—';
  if (seconds < 60) return '< 1 min';
  if (seconds < 3600) return `${Math.round(seconds / 60)} min`;
  if (seconds < 86400) {
    const h = Math.floor(seconds / 3600);
    const m = Math.round((seconds % 3600) / 60);
    return `${h}h ${m}min`;
  }
  return '>24h';
}

/**
 * Build the full ETA line, taking status into account.
 * @param {string} status
 * @param {number} percent
 * @param {number} etaSeconds
 * @returns {string}
 */
function etaLine(status, percent, etaSeconds) {
  if (status === 'Paused') return 'Paused';
  if (status === 'Indexed' || percent >= 100) return 'Complete';
  if (status === 'Pending') return '—';
  if (status === 'Error') return '—';
  return formatEta(etaSeconds);
}

// ── Status badge config ───────────────────────────────────────────────────────

const STATUS_BADGE = {
  Indexing: 'bg-blue-100 text-blue-700',
  Indexed:  'bg-green-100 text-green-700',
  Paused:   'bg-amber-100 text-amber-700',
  Pending:  'bg-gray-100 text-gray-600',
  Error:    'bg-red-100 text-red-700',
  Stalled:  'bg-orange-100 text-orange-700',
};

// ── FolderProgressRow ─────────────────────────────────────────────────────────

/**
 * One row for a single folder's ingestion status.
 * Manages its own local state for: stall detection, pause/resume pending, toast, modal.
 */
function FolderProgressRow({ folderName, data }) {
  const {
    percent = 0,
    filesDone = 0,
    filesTotal = 0,
    status = 'Pending',
    eta_seconds = 0,
    errors = [],
  } = data;

  // ── Stall detection: 0% while Indexing for > 30 s ────────────────────────
  // Computed each render (FolderProgressRow re-renders every 2 s via Zustand poll).
  // Writing to a ref during render is safe here — refs don't trigger re-renders.
  const stalledSinceRef = useRef(null);
  let isStalled = false;
  if (status === 'Indexing' && percent === 0) {
    if (!stalledSinceRef.current) stalledSinceRef.current = Date.now();
    isStalled = Date.now() - stalledSinceRef.current > 30_000;
  } else {
    stalledSinceRef.current = null;
  }

  // ── Pause/resume pending guard ────────────────────────────────────────────
  const [isPending, setIsPending] = useState(false);

  // ── Error toast ───────────────────────────────────────────────────────────
  const [toast, setToast] = useState(null);
  const toastTimerRef = useRef(null);

  function showToast(msg) {
    setToast(msg);
    clearTimeout(toastTimerRef.current);
    toastTimerRef.current = setTimeout(() => setToast(null), 3000);
  }

  useEffect(() => () => clearTimeout(toastTimerRef.current), []);

  // ── ErrorLogModal state ───────────────────────────────────────────────────
  const [modalOpen, setModalOpen] = useState(false);
  const errorBadgeRef = useRef(null);

  // ── Pause / Resume handler ────────────────────────────────────────────────
  const handlePauseResume = useCallback(async () => {
    if (isPending) return;
    const action = status === 'Paused' ? 'resume' : 'pause';
    setIsPending(true);
    try {
      await apiClient.patch('/ingest/folder', { folder: folderName, action });
    } catch {
      showToast(`Could not ${action} — please retry`);
    } finally {
      setIsPending(false);
    }
  }, [isPending, status, folderName]);

  // ── Derived display values ────────────────────────────────────────────────
  const clampedPercent = Math.min(100, Math.max(0, percent));
  const isComplete = status === 'Indexed' || clampedPercent >= 100;
  const isPaused = status === 'Paused';
  const canPauseResume = status === 'Indexing' || status === 'Paused';
  const displayStatus = isStalled ? 'Stalled' : status;
  const errorCount = errors.length;

  return (
    <div className="bg-white dark:bg-gray-800 rounded-lg border border-gray-100 dark:border-gray-700 p-4 shadow-sm">
      {/* ── Row: name + status badge ───────────────────────────────────────── */}
      <div className="flex items-center gap-2 mb-2">
        {/* Folder name — React text node (OWASP A03) */}
        <span className="text-sm font-semibold text-gray-800 dark:text-gray-100 truncate flex-1">
          {folderName}
        </span>

        {/* Status badge */}
        <span
          className={`
            inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium
            ${STATUS_BADGE[displayStatus] ?? 'bg-gray-100 text-gray-600'}
          `}
        >
          {displayStatus}
        </span>

        {/* Error count badge — opens modal */}
        {errorCount > 0 && (
          <button
            ref={errorBadgeRef}
            type="button"
            onClick={() => setModalOpen(true)}
            aria-label={`${errorCount} ingestion ${errorCount === 1 ? 'error' : 'errors'} — click to view`}
            className="bg-red-100 text-red-700 rounded-full px-2 py-0.5 text-xs cursor-pointer hover:bg-red-200 focus:outline-none focus:ring-2 focus:ring-red-400"
          >
            {errorCount} {errorCount === 1 ? 'error' : 'errors'}
          </button>
        )}
      </div>

      {/* ── Progress bar ──────────────────────────────────────────────────── */}
      <div
        role="progressbar"
        aria-valuenow={clampedPercent}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={`Ingestion progress for ${folderName}: ${clampedPercent}%`}
        className="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-2 overflow-hidden"
      >
        <div
          className={`
            h-2 rounded-full transition-all duration-500
            ${isComplete ? 'bg-green-500' : isPaused ? 'bg-amber-400' : 'bg-blue-600'}
          `}
          style={{ width: `${clampedPercent}%` }}
        />
      </div>

      {/* ── Bottom row: file count, ETA, Pause/Resume ─────────────────────── */}
      <div className="flex items-center justify-between mt-2 gap-3">
        {/* File count */}
        <span className="text-xs text-gray-500 dark:text-gray-400">
          {filesDone} / {filesTotal} files &mdash; ETA&nbsp;
          <span className="font-medium text-gray-700 dark:text-gray-300">
            {etaLine(status, clampedPercent, eta_seconds)}
          </span>
        </span>

        <div className="flex items-center gap-2 flex-shrink-0">
          {/* Complete checkmark */}
          {isComplete && (
            <span aria-label="Ingestion complete" className="text-green-600 text-lg leading-none">
              ✓
            </span>
          )}

          {/* Pause / Resume button */}
          {canPauseResume && !isComplete && (
            <button
              type="button"
              onClick={handlePauseResume}
              disabled={isPending}
              aria-label={`${isPaused ? 'Resume' : 'Pause'} ingestion for ${folderName}`}
              className={`
                px-3 py-1 text-sm font-medium rounded text-white
                focus:outline-none focus:ring-2 focus:ring-offset-1
                transition-colors
                ${isPending
                  ? 'opacity-50 cursor-not-allowed pointer-events-none bg-amber-400'
                  : isPaused
                    ? 'bg-green-500 hover:bg-green-600 focus:ring-green-400'
                    : 'bg-amber-500 hover:bg-amber-600 focus:ring-amber-400'
                }
              `}
            >
              {isPaused ? 'Resume' : 'Pause'}
            </button>
          )}
        </div>
      </div>

      {/* ── Transient error toast ──────────────────────────────────────────── */}
      {toast && (
        <div
          role="alert"
          className="mt-2 text-xs text-red-600 dark:text-red-400 bg-red-50 dark:bg-red-900/20 rounded px-3 py-1.5"
        >
          {toast}
        </div>
      )}

      {/* ── Error Log Modal ────────────────────────────────────────────────── */}
      {modalOpen && (
        <ErrorLogModal
          folderName={folderName}
          errors={errors}
          onClose={() => setModalOpen(false)}
          triggerRef={errorBadgeRef}
        />
      )}
    </div>
  );
}

// ── IngestionDashboard ────────────────────────────────────────────────────────

export default function IngestionDashboard() {
  const ingestionProgress = useAppStore((state) => state.ingestionProgress);
  const entries = Object.entries(ingestionProgress);

  // ── Empty state (AC-6) ────────────────────────────────────────────────────
  if (entries.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center gap-4 py-24 px-6 text-center">
        <p className="text-gray-500 dark:text-gray-400 text-sm max-w-sm">
          No ingestion in progress. Register a folder and start indexing to see progress here.
        </p>
        {/* Link to Folders view — parent App.jsx controls navigation */}
        <a
          href="#folders"
          className="text-blue-600 dark:text-blue-400 text-sm underline hover:no-underline focus:outline-none focus:ring-2 focus:ring-blue-400 rounded"
          onClick={(e) => {
            e.preventDefault();
            // Dispatch custom event so App.jsx can switch views without prop drilling
            window.dispatchEvent(new CustomEvent('rag:navigate', { detail: { view: 'folders' } }));
          }}
        >
          Go to Folder Manager
        </a>
      </div>
    );
  }

  return (
    <div className="p-6 max-w-3xl mx-auto">
      <h2 className="text-lg font-semibold text-gray-800 dark:text-gray-100 mb-4">
        Ingestion Dashboard
      </h2>
      <div className="flex flex-col gap-3">
        {entries.map(([folderName, data]) => (
          <FolderProgressRow key={folderName} folderName={folderName} data={data} />
        ))}
      </div>
    </div>
  );
}
