/**
 * ImageViewer.jsx — Fullscreen lightbox overlay for radiology image inspection (US_029, AC-3, AC-4).
 *
 * AC-3: Fixed full-viewport overlay (z-50); image max 90vw×90vh centred; close button top-right.
 * AC-4: Closes on Esc key, × button click, backdrop click, or browser back button (popstate).
 *       Focus is trapped inside the overlay while open (auto-focus close button on mount).
 *       No chat panel or Zustand state is lost on close.
 *
 * Edge cases:
 *   - Focus trap: overlay div captures Tab keydown and loops focus to the single close button.
 *   - popstate listener: pushes a history entry on mount; closes on popstate (back button).
 *   - `role="img"` + `aria-label` on the displayed image for screen readers.
 */

import React, { useCallback, useEffect, useRef } from 'react';

export default function ImageViewer({ imageUrl, fileName, onClose }) {
  const closeBtnRef = useRef(null);

  // ── Auto-focus close button on mount (AC-4, accessibility) ───────────────
  useEffect(() => {
    closeBtnRef.current?.focus();
  }, []);

  // ── Keyboard handler: Esc closes; Tab is trapped inside overlay (AC-4) ───
  const handleKeyDown = useCallback(
    (e) => {
      if (e.key === 'Escape') {
        onClose();
        return;
      }
      // Focus trap — only one focusable element (close button), so Tab does nothing
      if (e.key === 'Tab') {
        e.preventDefault();
        closeBtnRef.current?.focus();
      }
    },
    [onClose],
  );

  // ── popstate listener: browser back button closes lightbox (AC-4 edge case) ──
  useEffect(() => {
    // Push a history entry so back-button fires popstate instead of navigating away
    window.history.pushState({ lightbox: true }, '');

    const handlePopState = () => {
      onClose();
    };
    window.addEventListener('popstate', handlePopState);
    return () => {
      window.removeEventListener('popstate', handlePopState);
    };
  }, [onClose]);

  // ── Backdrop click (AC-4) — close when clicking the dark overlay, not the image ──
  const handleBackdropClick = useCallback(
    (e) => {
      if (e.target === e.currentTarget) {
        onClose();
      }
    },
    [onClose],
  );

  return (
    /* Overlay */
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`Image viewer: ${fileName}`}
      className="fixed inset-0 bg-black/85 flex items-center justify-center z-50"
      onClick={handleBackdropClick}
      onKeyDown={handleKeyDown}
      tabIndex={-1}
    >
      {/* Close button — positioned absolutely in the viewport corner (AC-3) */}
      <button
        ref={closeBtnRef}
        type="button"
        onClick={onClose}
        aria-label="Close image viewer"
        className="absolute top-4 right-4 text-white text-2xl font-bold hover:text-gray-300 focus:outline-none focus:ring-2 focus:ring-white leading-none"
      >
        ×
      </button>

      {/* Full-resolution image (AC-3) */}
      <img
        src={imageUrl}
        alt={fileName}
        role="img"
        aria-label={fileName}
        className="max-w-[90vw] max-h-[90vh] object-contain rounded select-none"
      />
    </div>
  );
}
