/**
 * appStore.js — Zustand global store for the Radiology RAG frontend (US_027, AC-4).
 *
 * Provides shared state for the chat interface, provider selection, folder
 * filtering, ingestion progress tracking, and retrieval modality.
 *
 * The store is created outside any React component so it survives Vite HMR
 * cycles without re-initialising to defaults on hot reload.
 *
 * Usage:
 *   import { useAppStore } from '@/store/appStore';
 *   const messages = useAppStore((state) => state.messages);
 *   const setMessages = useAppStore((state) => state.setMessages);
 *
 * Initial state shape (AC-4):
 *   messages          [] — chat history for the current session
 *   activeProvider    "claude" — active AI provider name
 *   selectedFolders   [] — folder names to restrict retrieval to
 *   ingestionProgress {} — map of folderName → IngestStatusResponse
 *   modality          "both" — retrieval modality: "text" | "images" | "both"
 *   activeCitation    null — citation string currently highlighted in SourceSidebar
 *   activeSources     [] — source objects for the most recent assistant answer (US_029)
 *   pollingError      false — true when GET /ingest/status polling has failed (US_030, AC-5)
 */

import { create } from 'zustand';

export const useAppStore = create((set) => ({
  // ── Initial state (AC-4, US_027; activeCitation US_028 AC-3; activeSources US_029; pollingError US_030) ──
  messages: [],
  activeProvider: 'claude',
  selectedFolders: [],
  ingestionProgress: {},
  modality: 'both',
  activeCitation: null,
  activeSources: [],
  pollingError: false,

  // ── Setter actions (AC-4) ─────────────────────────────────────────────────

  /**
   * Replace the full messages array.
   * @param {Array} messages
   */
  setMessages: (messages) => set({ messages }),

  /**
   * Set the active AI provider name (must be registered in ProviderRegistry).
   * @param {string} activeProvider
   */
  setActiveProvider: (activeProvider) => set({ activeProvider }),

  /**
   * Set the list of folder names used to filter retrieval.
   * @param {string[]} selectedFolders
   */
  setSelectedFolders: (selectedFolders) => set({ selectedFolders }),

  /**
   * Update ingestion progress for one or more folders.
   * Merges with existing progress map rather than replacing it.
   * @param {Object} progress — partial { [folderName]: IngestStatusResponse }
   */
  setIngestionProgress: (progress) =>
    set((state) => ({
      ingestionProgress: { ...state.ingestionProgress, ...progress },
    })),

  /**
   * Set the retrieval modality: "text" | "images" | "both".
   * @param {"text"|"images"|"both"} modality
   */
  setModality: (modality) => set({ modality }),

  /**
   * Set the active citation string so SourceSidebar can scroll to it.
   * Pass null to clear the active citation.
   * @param {string|null} citation — raw citation string e.g. "folder/file, page 3"
   */
  setActiveCitation: (citation) => set({ activeCitation: citation }),

  /**
   * Replace the active sources array for the current assistant answer.
   * Always replaces in full — not merged (US_029, AC-1; edge case: sources replaced mid-conversation).
   * @param {Array} sources — SourceObject[]
   */
  setActiveSources: (sources) => set({ activeSources: sources }),

  /**
   * Set the polling error flag for GET /ingest/status (US_030, AC-5).
   * Set to true after retries are exhausted; cleared to false on next successful poll.
   * Stale ingestionProgress data is retained when pollingError becomes true.
   * @param {boolean} flag
   */
  setPollingError: (flag) => set({ pollingError: flag }),
}));
