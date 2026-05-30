/**
 * client.test.js — Unit tests for API client module (US_027, AC-6).
 *
 * Coverage:
 *   TS-CL-001  apiClient has the correct baseURL
 *   TS-CL-002  createEventSource returns an EventSource-like object
 *   TS-CL-003  createEventSource URL includes the path argument
 *   TS-CL-004  createEventSource attaches an onerror handler
 *
 * jsdom does not implement EventSource; we provide a stub via vi.stubGlobal.
 */

import { describe, it, expect, beforeAll, afterAll, vi } from 'vitest';

// ── EventSource stub ──────────────────────────────────────────────────────────

class EventSourceStub {
  constructor(url) {
    this.url = url;
    this.onerror = null;
  }
  addEventListener() {}
  removeEventListener() {}
  close() {}
}

beforeAll(() => {
  vi.stubGlobal('EventSource', EventSourceStub);
});

afterAll(() => {
  vi.unstubAllGlobals();
});

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('apiClient', () => {
  // TS-CL-001
  it('has a baseURL pointing to the default backend', async () => {
    const { apiClient } = await import('@/api/client');
    // Defaults to http://localhost:8000 when VITE_API_URL is not set in test env
    expect(apiClient.defaults.baseURL).toMatch(/localhost:8000/);
  });

  it('sets Content-Type to application/json by default', async () => {
    const { apiClient } = await import('@/api/client');
    const contentType =
      apiClient.defaults.headers?.['Content-Type'] ??
      apiClient.defaults.headers?.common?.['Content-Type'] ??
      apiClient.defaults.headers?.post?.['Content-Type'];
    expect(contentType).toBe('application/json');
  });
});

describe('createEventSource', () => {
  // TS-CL-002
  it('returns an EventSource-like object', async () => {
    const { createEventSource } = await import('@/api/client');
    const es = createEventSource('/chat/stream');
    expect(es).toBeInstanceOf(EventSourceStub);
    expect(typeof es.close).toBe('function');
  });

  // TS-CL-003
  it('constructs URL containing the path argument', async () => {
    const { createEventSource } = await import('@/api/client');
    const es = createEventSource('/chat/stream');
    expect(es.url).toContain('/chat/stream');
  });

  it('includes the base URL in the EventSource URL', async () => {
    const { createEventSource } = await import('@/api/client');
    const es = createEventSource('/folders');
    expect(es.url).toMatch(/localhost:8000/);
  });

  // TS-CL-004
  it('attaches an onerror handler', async () => {
    const { createEventSource } = await import('@/api/client');
    const es = createEventSource('/chat/stream');
    expect(es.onerror).toBeTypeOf('function');
  });

  it('onerror handler logs CORS message to console.error', async () => {
    const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {});
    const { createEventSource } = await import('@/api/client');
    const es = createEventSource('/chat/stream');
    // Invoke the onerror handler
    es.onerror();
    expect(consoleSpy).toHaveBeenCalledWith(
      expect.stringContaining('EventSource connection failed'),
    );
    consoleSpy.mockRestore();
  });
});
