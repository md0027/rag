/**
 * SourceSidebar.jsx — Cited sources panel with image thumbnails and citation highlight (US_029).
 *
 * AC-1: Renders text source cards (folder, fileName, page, 120-char preview; `line-clamp-3`;
 *       `title` with first 300 chars); cards listed in activeSources order (relevance-ranked).
 * AC-2: Image thumbnails in `grid grid-cols-3 gap-2`, 80×80px; broken-image fallback placeholder.
 * AC-3/AC-4: Clicking a thumbnail opens ImageViewer lightbox.
 * AC-5: Empty state when activeSources is empty.
 * AC-6: Watches `activeCitation`; scrolls matching card into view + applies `ring-2 ring-yellow-400`
 *       for 1.5s; announces via `aria-live="polite"`.
 *
 * Edge cases:
 *   - >20 sources → show only first 20 + "Showing top 20 sources" label.
 *   - Sources replaced → sidebar resets scroll to top.
 *   - Broken thumbnail → `<img onError>` swaps to placeholder; clicking does not open lightbox.
 */

import React, {
  useCallback,
  useEffect,
  useRef,
  useState,
} from 'react';
import ImageViewer from './ImageViewer';
import FolderSelector from './FolderSelector';
import { useAppStore } from '@/store/appStore';

const MAX_SOURCES = 20;
const PREVIEW_CHARS = 120;
const TITLE_CHARS = 300;
const HIGHLIGHT_DURATION_MS = 1500;

/**
 * Derive a short key from a source object to match against activeCitation.
 * activeCitation format: "folder/fileName, page N" or "folder/fileName, section \"X\""
 * We match on the "folder/fileName" prefix.
 */
function sourceCitationKey(source) {
  return `${source.folder}/${source.fileName}`;
}

/**
 * Check whether a source matches the activeCitation string.
 * Handles "folder/file, page N" pattern from US_028 CitationBadge.
 */
function matchesCitation(source, activeCitation) {
  if (!activeCitation) return false;
  const key = sourceCitationKey(source);
  // activeCitation: "folder/file, page 3" → prefix before comma
  const citedFile = activeCitation.split(',')[0].trim();
  return key === citedFile;
}

// ── SourceCard sub-component ──────────────────────────────────────────────────

function SourceCard({ source, isHighlighted, cardRef }) {
  const preview = (source.text || '').slice(0, PREVIEW_CHARS);
  const titleText = (source.text || '').slice(0, TITLE_CHARS);

  return (
    <div
      ref={cardRef}
      title={titleText || undefined}
      className={`
        bg-white dark:bg-gray-800 rounded-lg shadow-sm p-3 text-left
        transition-all duration-300
        ${isHighlighted ? 'ring-2 ring-yellow-400' : ''}
      `}
    >
      <p className="text-xs text-gray-500 dark:text-gray-400 truncate">
        {source.folder} / {source.fileName}
      </p>
      {source.page != null && (
        <p className="text-xs text-gray-400 dark:text-gray-500 mt-0.5">
          Page {source.page}
        </p>
      )}
      {preview && (
        <p className="text-sm text-gray-700 dark:text-gray-300 mt-1 line-clamp-3">
          {preview}
        </p>
      )}
    </div>
  );
}

// ── ThumbnailCard sub-component ───────────────────────────────────────────────

function ThumbnailCard({ source, isHighlighted, cardRef, onOpen }) {
  const [imgError, setImgError] = useState(false);

  const handleKeyDown = useCallback(
    (e) => {
      if (!imgError && (e.key === 'Enter' || e.key === ' ')) {
        e.preventDefault();
        onOpen(source);
      }
    },
    [imgError, onOpen, source],
  );

  const handleClick = useCallback(() => {
    if (!imgError) {
      onOpen(source);
    }
  }, [imgError, onOpen, source]);

  return (
    <div
      ref={cardRef}
      className={`
        relative w-20 h-20 rounded overflow-hidden
        transition-all duration-300
        ${isHighlighted ? 'ring-2 ring-yellow-400' : ''}
        ${!imgError ? 'cursor-pointer hover:opacity-90 focus-within:ring-2 focus-within:ring-blue-400' : 'cursor-default'}
      `}
      onClick={handleClick}
      onKeyDown={handleKeyDown}
      tabIndex={imgError ? -1 : 0}
      role={imgError ? undefined : 'button'}
      aria-label={imgError ? `Image unavailable: ${source.fileName}` : `View ${source.fileName}`}
    >
      {imgError ? (
        /* Broken-image placeholder (edge case) */
        <div className="w-full h-full bg-gray-200 dark:bg-gray-700 flex items-center justify-center">
          <span className="text-xs text-gray-400 text-center px-1" aria-label="Image unavailable">
            Unavailable
          </span>
        </div>
      ) : (
        <img
          src={source.imageUrl}
          alt={source.fileName}
          className="w-full h-full object-cover"
          onError={() => setImgError(true)}
          draggable={false}
        />
      )}
    </div>
  );
}

// ── Main SourceSidebar ────────────────────────────────────────────────────────

export default function SourceSidebar() {
  const activeSources = useAppStore((state) => state.activeSources);
  const activeCitation = useAppStore((state) => state.activeCitation);

  const [lightboxSource, setLightboxSource] = useState(null);
  const [highlightedIndex, setHighlightedIndex] = useState(null);
  const [liveRegionText, setLiveRegionText] = useState('');

  const containerRef = useRef(null);
  // Per-card refs — keyed by index
  const cardRefs = useRef([]);

  const displayedSources = activeSources.slice(0, MAX_SOURCES);
  const truncated = activeSources.length > MAX_SOURCES;

  // ── Reset scroll to top when activeSources changes (edge case) ───────────
  useEffect(() => {
    if (containerRef.current) {
      containerRef.current.scrollTop = 0;
    }
    setHighlightedIndex(null);
  }, [activeSources]);

  // ── Citation highlight: scroll + ring for 1.5s (AC-6) ────────────────────
  useEffect(() => {
    if (!activeCitation) return;

    const idx = displayedSources.findIndex((s) => matchesCitation(s, activeCitation));
    if (idx === -1) return;

    setHighlightedIndex(idx);
    setLiveRegionText(`Source ${idx + 1} highlighted: ${activeCitation}`);

    const el = cardRefs.current[idx];
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }

    const timer = setTimeout(() => {
      setHighlightedIndex(null);
      setLiveRegionText('');
    }, HIGHLIGHT_DURATION_MS);

    return () => clearTimeout(timer);
  }, [activeCitation]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleOpenLightbox = useCallback((source) => {
    setLightboxSource(source);
  }, []);

  const handleCloseLightbox = useCallback(() => {
    setLightboxSource(null);
  }, []);

  return (
    <div ref={containerRef} className="flex flex-col h-full p-4 gap-3">
      {/* Screen reader live region for citation highlight announcements (AC-6) */}
      <div aria-live="polite" aria-atomic="true" className="sr-only">
        {liveRegionText}
      </div>

      {/* ── Folder filter (US_031 AC-3) ────────────────────────────────── */}
      <section aria-label="Filter by folder">
        <h2 className="text-sm font-semibold text-gray-700 dark:text-gray-300 mb-2">
          Filter by folder
        </h2>
        <FolderSelector
          folders={[...new Set(activeSources.map((s) => s.folder).filter(Boolean))]}
        />
      </section>

      <div className="border-t border-gray-100 dark:border-gray-800" />

      <h2 className="text-sm font-semibold text-gray-700 dark:text-gray-300 flex-shrink-0">
        Sources
      </h2>

      {/* ── Empty state (AC-5) ─────────────────────────────────────────── */}
      {displayedSources.length === 0 && (
        <p className="text-gray-400 dark:text-gray-500 text-sm mt-4 text-center select-none">
          Sources will appear here after your first question.
        </p>
      )}

      {/* ── Truncation label (edge case: >20 sources) ─────────────────── */}
      {truncated && (
        <p className="text-xs text-gray-400 dark:text-gray-500 flex-shrink-0">
          Showing top {MAX_SOURCES} sources
        </p>
      )}

      {/* ── Text source cards (AC-1) ───────────────────────────────────── */}
      {displayedSources
        .filter((s) => s.type === 'text')
        .map((source) => {
          // Find global index (for highlight and ref)
          const globalIdx = displayedSources.indexOf(source);
          return (
            <SourceCard
              key={`text-${globalIdx}`}
              source={source}
              isHighlighted={highlightedIndex === globalIdx}
              cardRef={(el) => { cardRefs.current[globalIdx] = el; }}
            />
          );
        })}

      {/* ── Image thumbnails (AC-2) ────────────────────────────────────── */}
      {displayedSources.some((s) => s.type === 'image') && (
        <div className="flex-shrink-0">
          <p className="text-xs text-gray-500 dark:text-gray-400 mb-2">Images</p>
          <div className="grid grid-cols-3 gap-2">
            {displayedSources
              .filter((s) => s.type === 'image')
              .map((source) => {
                const globalIdx = displayedSources.indexOf(source);
                return (
                  <ThumbnailCard
                    key={`img-${globalIdx}`}
                    source={source}
                    isHighlighted={highlightedIndex === globalIdx}
                    cardRef={(el) => { cardRefs.current[globalIdx] = el; }}
                    onOpen={handleOpenLightbox}
                  />
                );
              })}
          </div>
        </div>
      )}

      {/* ── Lightbox (AC-3, AC-4) ─────────────────────────────────────── */}
      {lightboxSource && (
        <ImageViewer
          imageUrl={lightboxSource.imageUrl}
          fileName={lightboxSource.fileName}
          onClose={handleCloseLightbox}
        />
      )}
    </div>
  );
}
