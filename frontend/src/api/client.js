/**
 * client.js — API client module for the Radiology RAG frontend (US_027, AC-6).
 *
 * Exports:
 *   apiClient         — axios instance for REST calls (GET, POST, etc.)
 *   createEventSource — factory for native EventSource instances (SSE)
 *
 * Base URL resolution:
 *   Uses `import.meta.env.VITE_API_URL` when set, falling back to
 *   `http://localhost:8000` if the env variable is absent.  No runtime
 *   error occurs if the variable is not defined (edge case, AC-6).
 *
 * EventSource CORS note:
 *   If the backend CORS configuration does not allow `http://localhost:5173`,
 *   the EventSource connection fails silently in the browser.  The `onerror`
 *   handler logs `"EventSource connection failed: check backend CORS"` to aid
 *   debugging.  Backend CORS is configured in US_002 / EP-TECH.
 */

import axios from 'axios';

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

// ── REST client (AC-6) ────────────────────────────────────────────────────────

/**
 * Pre-configured axios instance.
 *
 * All relative paths (e.g., `/folders`, `/chat`) are resolved against BASE_URL.
 * Content-Type defaults to `application/json` for POST requests.
 *
 * @example
 *   import { apiClient } from '@/api/client';
 *   const { data } = await apiClient.get('/folders');
 */
export const apiClient = axios.create({
  baseURL: BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// ── SSE client (AC-6) ─────────────────────────────────────────────────────────

/**
 * Create a native `EventSource` pointing to `BASE_URL + path`.
 *
 * Attaches a default `onerror` handler that logs a CORS diagnostic message.
 * Callers may override `onerror` after calling this factory if custom error
 * handling is needed.
 *
 * @param {string} path — e.g. `"/chat/stream"` (will be appended to BASE_URL)
 * @returns {EventSource}
 *
 * @example
 *   import { createEventSource } from '@/api/client';
 *   const es = createEventSource('/chat/stream');
 *   es.onmessage = (e) => console.log(e.data);
 *   // Cleanup:
 *   es.close();
 */
export function createEventSource(path) {
  const url = `${BASE_URL}${path}`;
  const es = new EventSource(url);

  es.onerror = () => {
    // eslint-disable-next-line no-console
    console.error('EventSource connection failed: check backend CORS');
  };

  return es;
}

// ── SSE-over-POST helper (US_028) ─────────────────────────────────────────────

/**
 * Open an SSE stream over a POST request (fetch-based, browser-compatible).
 *
 * The backend POST /chat endpoint returns `text/event-stream` when the client
 * sends `Accept: text/event-stream`.  Native EventSource is GET-only, so we
 * use fetch() + ReadableStream to replicate SSE semantics over POST.
 *
 * @param {string} path   — e.g. `"/chat"`
 * @param {Object} body   — JSON-serialisable request body
 * @returns {ReadableStream<string>} — async iterable; each value is the raw `data:` payload
 *
 * @example
 *   const stream = postStream('/chat', { message, provider, folders, modality });
 *   for await (const data of stream) {
 *     if (data === '[DONE]') break;
 *     appendToken(data);
 *   }
 */
export async function* postStream(path, body) {
  const response = await fetch(`${BASE_URL}${path}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
    },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });

      // Process complete SSE lines from the buffer
      const lines = buffer.split('\n');
      // Keep any incomplete trailing line in the buffer
      buffer = lines.pop() ?? '';

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          yield line.slice(6); // strip "data: " prefix
        }
      }
    }

    // Flush remaining buffer content
    if (buffer.startsWith('data: ')) {
      yield buffer.slice(6);
    }
  } finally {
    reader.cancel();
  }
}

export { BASE_URL };

