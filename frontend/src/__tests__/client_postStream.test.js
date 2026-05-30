/**
 * client_postStream.test.js — Unit tests for `postStream` in client.js (US_028).
 *
 * Tests:
 *   1. Yields SSE token from `data: hello` chunk
 *   2. Yields `[DONE]` token
 *   3. Handles chunked data split across multiple reads
 *   4. Throws on non-OK HTTP status
 *   5. Skips blank / heartbeat lines without error
 */

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

// ── ReadableStream helper ─────────────────────────────────────────────────────

/**
 * Build a fake fetch() that returns an SSE response whose body yields the
 * given chunks as Uint8Array values.
 */
function buildFakeFetch(chunks, status = 200) {
  const encoder = new TextEncoder();

  let chunkIndex = 0;
  const readable = new ReadableStream({
    pull(controller) {
      if (chunkIndex < chunks.length) {
        controller.enqueue(encoder.encode(chunks[chunkIndex]));
        chunkIndex += 1;
      } else {
        controller.close();
      }
    },
  });

  return vi.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    body: readable,
  });
}

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('postStream', () => {
  let postStream;

  beforeEach(async () => {
    // Reset module cache so each test gets a fresh import
    vi.resetModules();
    const mod = await import('@/api/client');
    postStream = mod.postStream;
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('yields SSE token from single data chunk', async () => {
    vi.stubGlobal('fetch', buildFakeFetch(['data: hello\n\n']));

    const results = [];
    for await (const data of postStream('/chat', {})) {
      results.push(data);
    }
    expect(results).toContain('hello');
  });

  it('yields [DONE] token', async () => {
    vi.stubGlobal('fetch', buildFakeFetch(['data: [DONE]\n\n']));

    const results = [];
    for await (const data of postStream('/chat', {})) {
      results.push(data);
    }
    expect(results).toContain('[DONE]');
  });

  it('handles chunked data split across multiple reads', async () => {
    // 'data: tok' in one chunk, 'en\n\n' in the next
    vi.stubGlobal('fetch', buildFakeFetch(['data: tok', 'en\n\n']));

    const results = [];
    for await (const data of postStream('/chat', {})) {
      results.push(data);
    }
    expect(results).toContain('token');
  });

  it('throws on non-OK HTTP status', async () => {
    vi.stubGlobal('fetch', buildFakeFetch([], 500));

    await expect(async () => {
      // eslint-disable-next-line no-unused-vars
      for await (const _ of postStream('/chat', {})) {
        // should not reach here
      }
    }).rejects.toThrow('HTTP 500');
  });

  it('skips blank / heartbeat lines without error', async () => {
    vi.stubGlobal(
      'fetch',
      buildFakeFetch(['\n\ndata: real\n\n\n\n']),
    );

    const results = [];
    for await (const data of postStream('/chat', {})) {
      results.push(data);
    }
    expect(results).toEqual(['real']);
  });
});
