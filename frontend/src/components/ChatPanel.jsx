/**
 * ChatPanel.jsx — Full chat panel with SSE streaming, auto-scroll, and input (US_028).
 *
 * AC-1: Renders messages from Zustand in chronological order via MessageBubble.
 * AC-2: POSTs request body with `Accept: text/event-stream`; appends tokens to
 *       in-progress bubble; commits completed message to Zustand on [DONE].
 * AC-3: Citation parsing is handled inside MessageBubble / CitationBadge.
 * AC-4: Enter submits; Shift+Enter newlines; send button disabled while streaming.
 * AC-5: Auto-scrolls to bottom if within 50px; "Scroll to bottom" button otherwise.
 * AC-6: Network/stream error replaces in-progress bubble with error message; re-enables send.
 *
 * SSE design note:
 *   The backend exposes `POST /chat` returning `text/event-stream`.  Native
 *   EventSource is GET-only and cannot carry a JSON body.  `postStream()` from
 *   `@/api/client` implements SSE-over-POST using fetch() + ReadableStream.
 *
 * Edge cases handled:
 *   - Empty/whitespace input → submission blocked
 *   - Concurrent streams → send stays disabled for the duration of the stream
 *   - rehype-raw NOT enabled in MessageBubble (XSS guard)
 *   - Stale-closure guard: a ref mirrors `messages` so async callbacks always
 *     read the latest committed list.
 */

import React, {
  useCallback,
  useEffect,
  useRef,
  useState,
} from 'react';
import MessageBubble from './MessageBubble';
import { useAppStore } from '@/store/appStore';
import { postStream } from '@/api/client';

const ERROR_TEXT = 'Answer could not be retrieved \u2014 please try again.';
const SCROLL_THRESHOLD_PX = 50;

let _idCounter = 0;
function nextId() {
  _idCounter += 1;
  return _idCounter;
}

export default function ChatPanel() {
  const messages = useAppStore((state) => state.messages);
  const setMessages = useAppStore((state) => state.setMessages);
  const activeProvider = useAppStore((state) => state.activeProvider);
  const selectedFolders = useAppStore((state) => state.selectedFolders);
  const modality = useAppStore((state) => state.modality);

  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingText, setStreamingText] = useState('');
  const [showScrollBtn, setShowScrollBtn] = useState(false);

  const listRef = useRef(null);
  const abortRef = useRef(null); // AbortController for the current fetch
  const userAtBottomRef = useRef(true);

  // Mirror of `messages` that stays current inside async callbacks (stale-closure guard)
  const messagesRef = useRef(messages);
  useEffect(() => {
    messagesRef.current = messages;
  }, [messages]);

  // ── Scroll helpers (AC-5) ─────────────────────────────────────────────────

  const scrollToBottom = useCallback(() => {
    if (listRef.current) {
      listRef.current.scrollTop = listRef.current.scrollHeight;
    }
  }, []);

  const checkAtBottom = useCallback(() => {
    const el = listRef.current;
    if (!el) return true;
    return el.scrollHeight - el.scrollTop - el.clientHeight <= SCROLL_THRESHOLD_PX;
  }, []);

  const handleScroll = useCallback(() => {
    const atBottom = checkAtBottom();
    userAtBottomRef.current = atBottom;
    setShowScrollBtn(!atBottom);
  }, [checkAtBottom]);

  // Auto-scroll when messages or streaming text change, if user is at bottom
  useEffect(() => {
    if (userAtBottomRef.current) {
      scrollToBottom();
    }
  }, [messages, streamingText, scrollToBottom]);

  // ── SSE-over-POST streaming via postStream() (AC-2, AC-6) ─────────────────

  const startStream = useCallback(
    async (userMessage) => {
      // Abort any in-flight fetch (concurrent-stream guard)
      if (abortRef.current) {
        abortRef.current.abort();
      }
      const controller = new AbortController();
      abortRef.current = controller;

      setIsStreaming(true);
      setStreamingText('');
      userAtBottomRef.current = true; // snap to bottom when new stream starts
      scrollToBottom();

      let accumulated = '';

      try {
        const body = {
          message: userMessage,
          provider: activeProvider,
          folders: selectedFolders,
          modality,
        };

        for await (const data of postStream('/chat', body)) {
          if (controller.signal.aborted) break;

          if (data === '[DONE]') {
            break;
          }

          // Try to parse an error envelope from sse_relay.py
          try {
            const parsed = JSON.parse(data);
            if (parsed.error) {
              const errMsg = {
                id: nextId(),
                role: 'assistant',
                text: ERROR_TEXT,
                isStreaming: false,
              };
              setMessages([...messagesRef.current, errMsg]);
              setStreamingText('');
              setIsStreaming(false);
              return;
            }
          } catch {
            // Not a JSON payload — it's a raw SSE token
          }

          accumulated += data;
          setStreamingText(accumulated);
        }

        // Commit completed message only if we received content and were not aborted
        if (!controller.signal.aborted) {
          const assistantMsg = {
            id: nextId(),
            role: 'assistant',
            text: accumulated,
            isStreaming: false,
          };
          setMessages([...messagesRef.current, assistantMsg]);
        }
      } catch (err) {
        if (controller.signal.aborted) return; // intentional cancel — no error bubble
        // AC-6: show user-friendly error message
        // eslint-disable-next-line no-console
        console.error('ChatPanel stream error:', err);
        const errMsg = {
          id: nextId(),
          role: 'assistant',
          text: ERROR_TEXT,
          isStreaming: false,
        };
        setMessages([...messagesRef.current, errMsg]);
      } finally {
        setStreamingText('');
        setIsStreaming(false);
        abortRef.current = null;
      }
    },
    [activeProvider, modality, selectedFolders, setMessages, scrollToBottom],
  );

  // Cleanup any in-flight request on unmount
  useEffect(() => {
    return () => {
      if (abortRef.current) {
        abortRef.current.abort();
      }
    };
  }, []);

  // ── Input handlers (AC-4) ─────────────────────────────────────────────────

  const handleSubmit = useCallback(() => {
    const trimmed = input.trim();
    if (!trimmed || isStreaming) return;

    const userMsg = { id: nextId(), role: 'user', text: trimmed, isStreaming: false };
    setMessages([...messagesRef.current, userMsg]);
    setInput('');
    startStream(trimmed);
  }, [input, isStreaming, setMessages, startStream]);

  const handleKeyDown = useCallback(
    (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        handleSubmit();
      }
      // Shift+Enter: default textarea newline behaviour — no override needed
    },
    [handleSubmit],
  );

  // ── Render ────────────────────────────────────────────────────────────────

  // Build the visible message list: committed messages + in-progress streaming bubble
  const visibleMessages = isStreaming
    ? [
        ...messages,
        { id: 'streaming', role: 'assistant', text: streamingText, isStreaming: true },
      ]
    : messages;

  const canSubmit = input.trim().length > 0 && !isStreaming;

  return (
    <div className="flex flex-col h-full min-h-0">
      {/* ── Message list (AC-1, AC-5) ─────────────────────────────────────── */}
      <div
        ref={listRef}
        onScroll={handleScroll}
        role="list"
        aria-label="Chat messages"
        className="flex-1 overflow-y-auto px-4 py-4 space-y-1 scroll-smooth"
      >
        {visibleMessages.length === 0 && (
          <p className="text-center text-gray-400 dark:text-gray-500 mt-16 select-none">
            Ask a radiology question to get started.
          </p>
        )}
        {visibleMessages.map((msg) => (
          <MessageBubble key={msg.id} message={msg} />
        ))}
      </div>

      {/* ── Scroll-to-bottom button (AC-5) ───────────────────────────────── */}
      {showScrollBtn && (
        <div className="flex justify-center pb-1">
          <button
            type="button"
            onClick={() => {
              userAtBottomRef.current = true;
              setShowScrollBtn(false);
              scrollToBottom();
            }}
            className="
              text-xs bg-gray-200 dark:bg-gray-700
              text-gray-700 dark:text-gray-200
              rounded-full px-3 py-1
              shadow hover:bg-gray-300 dark:hover:bg-gray-600
              focus:outline-none focus:ring-2 focus:ring-gray-400
              transition-colors
            "
            aria-label="Scroll to bottom of chat"
          >
            ↓ Scroll to bottom
          </button>
        </div>
      )}

      {/* ── Input area (AC-4) ─────────────────────────────────────────────── */}
      <div className="border-t border-gray-200 dark:border-gray-700 px-4 py-3 flex gap-2 items-end bg-white dark:bg-gray-900">
        <textarea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          rows={1}
          placeholder="Ask a radiology question… (Enter to send, Shift+Enter for newline)"
          disabled={isStreaming}
          aria-label="Message input"
          className="
            flex-1 resize-none rounded-xl border border-gray-300 dark:border-gray-600
            bg-gray-50 dark:bg-gray-800 text-gray-900 dark:text-gray-100
            px-3 py-2 text-sm
            focus:outline-none focus:ring-2 focus:ring-blue-400
            disabled:opacity-50
            max-h-40 overflow-y-auto
          "
          style={{ minHeight: '2.5rem' }}
        />

        <button
          type="button"
          onClick={handleSubmit}
          disabled={!canSubmit}
          aria-label={isStreaming ? 'Generating response…' : 'Send message'}
          className="
            flex-shrink-0 rounded-xl px-4 py-2 text-sm font-medium
            bg-blue-500 text-white
            hover:bg-blue-600 disabled:opacity-40 disabled:cursor-not-allowed
            focus:outline-none focus:ring-2 focus:ring-blue-400
            transition-colors flex items-center gap-1.5
          "
        >
          {isStreaming ? (
            <>
              {/* Loading spinner (AC-4) */}
              <span
                className="inline-block w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"
                aria-hidden="true"
              />
              <span>Generating…</span>
            </>
          ) : (
            'Send'
          )}
        </button>
      </div>
    </div>
  );
}
