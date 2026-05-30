/**
 * FolderManager.jsx — Folder list panel with status badges and ingestion metadata (US_031).
 *
 * AC-1: Each folder card shows name, path (40-char middle-ellipsis), size, file count, status badge.
 * AC-2: `useQuery` polling `GET /folders` every 5s; loading skeleton on initial load;
 *       error banner if query fails after 3 retries.
 * AC-5: Empty state with "Register Folder" call-to-action when folder list is empty.
 * AC-6: Error folders have `border-l-4 border-red-500`; error badge tooltip = first error message.
 *
 * Edge cases:
 *   - Path truncated at 40 chars with middle ellipsis; full path in `title` attr.
 *   - Folder names rendered as React text — no dangerouslySetInnerHTML (OWASP A03).
 *   - Indexing badge has `animate-pulse`.
 *   - >50 folders → "Showing all N folders" note + max-h-[70vh] scroll container.
 *   - 0 indexed files → "0 files indexed" + Pending badge.
 *
 * FolderMeta shape (from GET /folders → FolderListResponse):
 *   { name: string, path: string, file_count: number, size_bytes: number,
 *     status: "Indexed"|"Indexing"|"Pending"|"Error", errors?: string[] }
 */

import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { apiClient } from '@/api/client';

const LARGE_FOLDER_THRESHOLD = 50;

// ── Utility helpers ───────────────────────────────────────────────────────────

/**
 * Truncate a path to `maxLen` characters using middle ellipsis.
 * e.g. "/home/user/radiology/notes" → "/home/u…s/notes"
 */
function truncatePath(path, maxLen = 40) {
  if (!path || path.length <= maxLen) return path;
  const half = Math.floor((maxLen - 1) / 2);
  return `${path.slice(0, half)}\u2026${path.slice(path.length - half)}`;
}

/**
 * Format bytes to human-readable MB or GB string.
 */
function formatSize(bytes) {
  if (bytes == null) return '—';
  if (bytes < 1_000_000) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1_000_000_000) return `${(bytes / 1_000_000).toFixed(1)} MB`;
  return `${(bytes / 1_000_000_000).toFixed(2)} GB`;
}

// ── Status badge configuration ────────────────────────────────────────────────

const STATUS_CONFIG = {
  Indexed: {
    label: 'Indexed',
    classes: 'bg-green-100 text-green-700',
    pulse: false,
  },
  Indexing: {
    label: 'Indexing',
    classes: 'bg-amber-100 text-amber-700 animate-pulse',
    pulse: true,
  },
  Pending: {
    label: 'Pending',
    classes: 'bg-gray-100 text-gray-600',
    pulse: false,
  },
  Error: {
    label: 'Error',
    classes: 'bg-red-100 text-red-700 border border-red-300',
    pulse: false,
  },
};

// ── Sub-components ────────────────────────────────────────────────────────────

function StatusBadge({ status, errors }) {
  const config = STATUS_CONFIG[status] ?? STATUS_CONFIG.Pending;
  const tooltipText = status === 'Error' && errors?.length > 0 ? errors[0] : undefined;

  return (
    <span
      title={tooltipText}
      className={`
        inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium
        ${config.classes}
      `}
    >
      {config.label}
    </span>
  );
}

function FolderCard({ folder }) {
  const isError = folder.status === 'Error';
  const displayPath = truncatePath(folder.path);

  return (
    <div
      tabIndex={0}
      className={`
        bg-white dark:bg-gray-800 rounded-lg shadow-sm p-4
        focus:outline-none focus:ring-2 focus:ring-blue-400
        ${isError ? 'border-l-4 border-red-500' : 'border border-transparent'}
      `}
    >
      <div className="flex items-start justify-between gap-2">
        {/* Folder name — React text node, no dangerouslySetInnerHTML (OWASP A03) */}
        <p className="text-sm font-semibold text-gray-800 dark:text-gray-100 truncate">
          {folder.name}
        </p>
        <StatusBadge status={folder.status} errors={folder.errors} />
      </div>

      {/* Path — middle-ellipsis truncated; full path in title */}
      <p
        title={folder.path}
        className="text-xs text-gray-400 dark:text-gray-500 mt-0.5 truncate font-mono"
      >
        {displayPath}
      </p>

      {/* Metadata row */}
      <div className="flex items-center gap-3 mt-2 text-xs text-gray-500 dark:text-gray-400">
        <span>{folder.file_count ?? 0} files indexed</span>
        <span>{formatSize(folder.size_bytes)}</span>
      </div>
    </div>
  );
}

/** Loading skeleton — three placeholder cards */
function LoadingSkeleton() {
  return (
    <div className="flex flex-col gap-3" aria-label="Loading folders…" aria-busy="true">
      {[1, 2, 3].map((i) => (
        <div
          key={i}
          className="bg-white dark:bg-gray-800 rounded-lg shadow-sm p-4 animate-pulse"
        >
          <div className="h-4 bg-gray-200 dark:bg-gray-700 rounded w-1/2 mb-2" />
          <div className="h-3 bg-gray-100 dark:bg-gray-600 rounded w-3/4 mb-3" />
          <div className="h-3 bg-gray-100 dark:bg-gray-600 rounded w-1/3" />
        </div>
      ))}
    </div>
  );
}

// ── Main FolderManager ────────────────────────────────────────────────────────

export default function FolderManager() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['folders'],
    queryFn: () => apiClient.get('/folders').then((r) => r.data.folders ?? []),
    refetchInterval: 5000,
  });

  const folders = data ?? [];
  const isLarge = folders.length > LARGE_FOLDER_THRESHOLD;

  // ── Loading state (AC-2) ──────────────────────────────────────────────────
  if (isLoading) {
    return (
      <div className="p-4">
        <h2 className="text-base font-semibold text-gray-800 dark:text-gray-100 mb-4">
          Folders
        </h2>
        <LoadingSkeleton />
      </div>
    );
  }

  // ── Error state (AC-2) ────────────────────────────────────────────────────
  if (isError) {
    return (
      <div className="p-4">
        <h2 className="text-base font-semibold text-gray-800 dark:text-gray-100 mb-4">
          Folders
        </h2>
        <div
          role="alert"
          className="rounded-lg border border-red-300 bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-300 px-4 py-3 text-sm"
        >
          Unable to load folders. Please check the backend and try again.
        </div>
      </div>
    );
  }

  // ── Empty state (AC-5) ────────────────────────────────────────────────────
  if (folders.length === 0) {
    return (
      <div className="p-4 flex flex-col items-center justify-center gap-4 mt-12 text-center">
        <p className="text-gray-500 dark:text-gray-400 text-sm max-w-xs">
          No folders registered. Use the &ldquo;Register Folder&rdquo; button to add your study notes.
        </p>
        {/* Placeholder CTA — registration flow wired in EP-008/US_036 */}
        <button
          type="button"
          disabled
          title="Folder registration is available in a future update"
          className="px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-medium opacity-60 cursor-not-allowed"
        >
          Register Folder
        </button>
      </div>
    );
  }

  // ── Folder list (AC-1) ────────────────────────────────────────────────────
  return (
    <div className="p-4">
      <div className="flex items-center justify-between mb-4 gap-2">
        <h2 className="text-base font-semibold text-gray-800 dark:text-gray-100">
          Folders
        </h2>
        {/* >50 folders note (edge case) */}
        {isLarge && (
          <span className="text-xs text-gray-400 dark:text-gray-500">
            Showing all {folders.length} folders
          </span>
        )}
      </div>

      <div className="flex flex-col gap-3 max-h-[70vh] overflow-y-auto pr-1">
        {folders.map((folder) => (
          <FolderCard key={folder.name} folder={folder} />
        ))}
      </div>
    </div>
  );
}
