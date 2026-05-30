/**
 * FolderSelector.jsx — Checkbox list for scoping chat queries to specific folders (US_031, AC-3, AC-4).
 *
 * AC-3: Renders one checkbox per folder name; toggling updates Zustand `selectedFolders`.
 *       "Select All" adds all folders; "Deselect All" clears the selection.
 * AC-4: `selectedFolders` is read from Zustand in ChatPanel.jsx at submit time (US_028) — no
 *       additional wiring required here.
 *
 * Props:
 *   folders  {string[]}  List of folder names to display. Sourced from the folder API (US_031 AC-1)
 *                        or from activeSources folder names when embedded in SourceSidebar.
 *
 * Accessibility:
 *   - Explicit `<label>` wrapping each `<input type="checkbox">` for screen reader association.
 *   - "Select all folders" aria-label on Select All button.
 *   - Folder names rendered as React text nodes (never dangerouslySetInnerHTML) — OWASP A03.
 *
 * Edge cases:
 *   - Select All disabled + `opacity-50` when folders prop is empty.
 *   - If a folder in `selectedFolders` is no longer in `folders`, it is silently retained in
 *     Zustand (stale selection); callers are responsible for deriving the effective scope.
 */

import React, { useCallback } from 'react';
import { useAppStore } from '@/store/appStore';

export default function FolderSelector({ folders = [] }) {
  const selectedFolders = useAppStore((state) => state.selectedFolders);
  const setSelectedFolders = useAppStore((state) => state.setSelectedFolders);

  const isEmpty = folders.length === 0;

  const handleToggle = useCallback(
    (folderName) => {
      const isSelected = selectedFolders.includes(folderName);
      if (isSelected) {
        setSelectedFolders(selectedFolders.filter((f) => f !== folderName));
      } else {
        setSelectedFolders([...selectedFolders, folderName]);
      }
    },
    [selectedFolders, setSelectedFolders],
  );

  const handleSelectAll = useCallback(() => {
    setSelectedFolders([...folders]);
  }, [folders, setSelectedFolders]);

  const handleDeselectAll = useCallback(() => {
    setSelectedFolders([]);
  }, [setSelectedFolders]);

  return (
    <div className="flex flex-col gap-1">
      {/* Select All / Deselect All controls */}
      <div className="flex items-center gap-2 mb-1">
        <button
          type="button"
          onClick={handleSelectAll}
          disabled={isEmpty}
          aria-label="Select all folders"
          className={`
            text-xs px-2 py-0.5 rounded border
            border-gray-300 dark:border-gray-600
            bg-gray-50 dark:bg-gray-800
            text-gray-600 dark:text-gray-300
            hover:bg-gray-100 dark:hover:bg-gray-700
            focus:outline-none focus:ring-2 focus:ring-blue-400
            transition-colors
            ${isEmpty ? 'opacity-50 cursor-not-allowed' : ''}
          `}
        >
          Select All
        </button>
        <button
          type="button"
          onClick={handleDeselectAll}
          disabled={selectedFolders.length === 0}
          aria-label="Deselect all folders"
          className={`
            text-xs px-2 py-0.5 rounded border
            border-gray-300 dark:border-gray-600
            bg-gray-50 dark:bg-gray-800
            text-gray-600 dark:text-gray-300
            hover:bg-gray-100 dark:hover:bg-gray-700
            focus:outline-none focus:ring-2 focus:ring-blue-400
            transition-colors
            ${selectedFolders.length === 0 ? 'opacity-50 cursor-not-allowed' : ''}
          `}
        >
          Deselect All
        </button>
      </div>

      {/* Empty state */}
      {isEmpty && (
        <p className="text-xs text-gray-400 dark:text-gray-500 italic">
          No folders available.
        </p>
      )}

      {/* Checkbox list */}
      {folders.map((folderName) => {
        const isChecked = selectedFolders.includes(folderName);
        const id = `folder-checkbox-${folderName}`;
        return (
          <label
            key={folderName}
            htmlFor={id}
            className="flex items-center gap-2 cursor-pointer rounded px-1 py-0.5 hover:bg-gray-100 dark:hover:bg-gray-800 group"
          >
            <input
              id={id}
              type="checkbox"
              checked={isChecked}
              onChange={() => handleToggle(folderName)}
              className="w-3.5 h-3.5 rounded accent-blue-600 focus:ring-2 focus:ring-blue-400"
            />
            {/* Folder name as React text node — no dangerouslySetInnerHTML (OWASP A03) */}
            <span className="text-xs text-gray-700 dark:text-gray-300 truncate">
              {folderName}
            </span>
          </label>
        );
      })}
    </div>
  );
}
