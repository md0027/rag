/**
 * MessageBubble.jsx — Renders a single chat message with markdown and citations (US_028, AC-1, AC-3).
 *
 * Props:
 *   message  {Object}  Message object: { id, role: "user"|"assistant", text, isStreaming? }
 *
 * Citation parsing (AC-3):
 *   Extracts `[folder/file, page N]` and `[folder/file, section "X"]` markers from text.
 *   Each marker is replaced inline with a `CitationBadge`.  If no markers are found the
 *   text renders as plain markdown without errors.
 *
 * Security (edge case):
 *   `react-markdown` is used with default settings — `rehype-raw` is NOT included,
 *   preventing raw HTML injection / XSS.
 *
 * Streaming indicator:
 *   When `message.isStreaming === true`, a blinking `|` cursor is appended via CSS animation.
 */

import React, { useCallback } from 'react';
import ReactMarkdown from 'react-markdown';
import CitationBadge from './CitationBadge';
import { useAppStore } from '@/store/appStore';

// Matches: [folder/file, page N] or [folder/file, section "X"]
const CITATION_REGEX = /\[([^\]]+?,\s*(?:page\s+\d+|section\s+"[^"]*"))\]/g;

/**
 * Split `text` into an array of string segments and CitationBadge elements.
 * This allows ReactMarkdown to render the text portions while we inject React
 * elements for citations between them.
 */
function parseCitations(text, onCitationClick) {
  const parts = [];
  let lastIndex = 0;
  let match;
  const regex = new RegExp(CITATION_REGEX.source, 'g');

  while ((match = regex.exec(text)) !== null) {
    // Text segment before citation
    if (match.index > lastIndex) {
      parts.push(text.slice(lastIndex, match.index));
    }
    const fullCitation = match[1];
    // Use the part before the comma as the display label
    const label = fullCitation.split(',')[0].trim();
    parts.push(
      <CitationBadge
        key={`${match.index}-${fullCitation}`}
        label={label}
        citation={fullCitation}
        onClick={() => onCitationClick(fullCitation)}
      />,
    );
    lastIndex = match.index + match[0].length;
  }

  // Remaining text after last citation
  if (lastIndex < text.length) {
    parts.push(text.slice(lastIndex));
  }

  return parts;
}

export default function MessageBubble({ message }) {
  const setActiveCitation = useAppStore((state) => state.setActiveCitation);
  const isUser = message.role === 'user';

  const handleCitationClick = useCallback(
    (citation) => {
      setActiveCitation(citation);
    },
    [setActiveCitation],
  );

  // Parse text into segments: strings and CitationBadge elements
  const contentParts = parseCitations(message.text || '', handleCitationClick);

  // Render each string segment through ReactMarkdown, badges as-is
  const renderedContent = contentParts.map((part, i) => {
    if (typeof part === 'string') {
      return (
        <ReactMarkdown
          key={i}
          // rehype-raw intentionally NOT included (XSS guard, edge case)
          components={{
            // Ensure inline code uses a consistent style
            code: ({ children, ...props }) => (
              <code
                className="bg-gray-200 dark:bg-gray-700 rounded px-1 text-sm font-mono"
                {...props}
              >
                {children}
              </code>
            ),
          }}
        >
          {part}
        </ReactMarkdown>
      );
    }
    return part;
  });

  return (
    <div
      className={`flex w-full mb-3 ${isUser ? 'justify-end' : 'justify-start'}`}
      role="listitem"
    >
      <div
        className={`
          max-w-[75%] rounded-2xl px-4 py-3 text-sm leading-relaxed
          ${isUser
            ? 'bg-blue-100 dark:bg-blue-900 text-blue-900 dark:text-blue-100 rounded-br-none'
            : 'bg-gray-100 dark:bg-gray-800 text-gray-900 dark:text-gray-100 rounded-bl-none'
          }
        `}
      >
        {/* Prose content */}
        <div className="prose prose-sm dark:prose-invert max-w-none break-words">
          {renderedContent}
        </div>

        {/* Streaming cursor (AC-2) */}
        {message.isStreaming && (
          <span
            className="inline-block w-0.5 h-4 bg-current ml-0.5 animate-pulse"
            aria-hidden="true"
          />
        )}
      </div>
    </div>
  );
}
