/**
 * SourceSidebar.test.jsx — Unit tests for SourceSidebar (US_029, AC-1 through AC-6).
 *
 * Tests:
 *   1.  Empty state when activeSources = []
 *   2.  Text source card renders folder, fileName, page
 *   3.  Text source card preview truncated to 120 chars
 *   4.  Text source card title attr = first 300 chars of text
 *   5.  Image thumbnails rendered in grid with alt text
 *   6.  Thumbnail click opens ImageViewer lightbox
 *   7.  Thumbnail Enter key opens ImageViewer
 *   8.  Broken image shows placeholder, click does NOT open lightbox
 *   9.  >20 sources shows "Showing top 20 sources" + only 20 cards
 *  10.  activeCitation matching source applies ring-yellow-400
 *  11.  Highlight ring removed after 1.5s (fake timers)
 *  12.  activeCitation non-matching → no ring-yellow-400
 *  13.  aria-live region text updated on citation highlight
 *  14.  activeSources change resets highlight state
 */

import React from 'react';
import {
  describe,
  it,
  expect,
  vi,
  beforeEach,
  afterEach,
} from 'vitest';
import {
  render,
  screen,
  fireEvent,
  waitFor,
  act,
} from '@testing-library/react';
import { useAppStore } from '@/store/appStore';
import SourceSidebar from '@/components/SourceSidebar';

// ── Stub history.pushState to avoid jsdom warnings when ImageViewer mounts ───
beforeEach(() => {
  vi.spyOn(window.history, 'pushState').mockImplementation(() => {});
});

afterEach(() => {
  vi.restoreAllMocks();
});

// ── Store reset ───────────────────────────────────────────────────────────────

const initialState = {
  messages: [],
  activeProvider: 'claude',
  selectedFolders: [],
  ingestionProgress: {},
  modality: 'both',
  activeCitation: null,
  activeSources: [],
};

beforeEach(() => {
  useAppStore.setState(initialState);
});

// ── Source fixtures ───────────────────────────────────────────────────────────

const TEXT_SOURCE = {
  type: 'text',
  folder: 'chest',
  fileName: 'pa_view.pdf',
  page: 3,
  text: 'The posteroanterior view shows increased opacity in the left lower lobe consistent with consolidation.',
  score: 0.95,
};

const IMAGE_SOURCE = {
  type: 'image',
  folder: 'chest',
  fileName: 'ct_axial.png',
  imageUrl: 'http://localhost:8000/static/chest/ct_axial.png',
  score: 0.88,
};

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('SourceSidebar', () => {
  it('shows empty state when activeSources is empty', () => {
    render(<SourceSidebar />);
    expect(
      screen.getByText(/sources will appear here after your first question/i),
    ).toBeInTheDocument();
  });

  it('renders text source card with folder, fileName, and page', () => {
    useAppStore.setState({ activeSources: [TEXT_SOURCE] });
    render(<SourceSidebar />);
    expect(screen.getByText(/chest/)).toBeInTheDocument();
    expect(screen.getByText(/pa_view\.pdf/)).toBeInTheDocument();
    expect(screen.getByText(/Page 3/)).toBeInTheDocument();
  });

  it('text source preview is at most 120 characters', () => {
    const longText = 'A'.repeat(300);
    useAppStore.setState({
      activeSources: [{ ...TEXT_SOURCE, text: longText }],
    });
    render(<SourceSidebar />);
    // The preview paragraph should contain at most 120 chars
    const preview = longText.slice(0, 120);
    expect(screen.getByText(preview)).toBeInTheDocument();
  });

  it('text source card title attr contains first 300 chars of text', () => {
    const longText = 'B'.repeat(500);
    useAppStore.setState({
      activeSources: [{ ...TEXT_SOURCE, text: longText }],
    });
    const { container } = render(<SourceSidebar />);
    const card = container.querySelector('[title]');
    expect(card?.title).toBe(longText.slice(0, 300));
  });

  it('renders image thumbnail with correct alt text', () => {
    useAppStore.setState({ activeSources: [IMAGE_SOURCE] });
    render(<SourceSidebar />);
    const img = screen.getByRole('img', { name: IMAGE_SOURCE.fileName });
    expect(img).toHaveAttribute('src', IMAGE_SOURCE.imageUrl);
    expect(img).toHaveAttribute('alt', IMAGE_SOURCE.fileName);
  });

  it('thumbnail click opens ImageViewer lightbox', async () => {
    useAppStore.setState({ activeSources: [IMAGE_SOURCE] });
    render(<SourceSidebar />);
    const thumbnail = screen.getByRole('button', { name: /view ct_axial\.png/i });
    fireEvent.click(thumbnail);
    await waitFor(() =>
      expect(screen.getByRole('dialog')).toBeInTheDocument(),
    );
  });

  it('thumbnail Enter key opens ImageViewer lightbox', async () => {
    useAppStore.setState({ activeSources: [IMAGE_SOURCE] });
    render(<SourceSidebar />);
    const thumbnail = screen.getByRole('button', { name: /view ct_axial\.png/i });
    fireEvent.keyDown(thumbnail, { key: 'Enter' });
    await waitFor(() =>
      expect(screen.getByRole('dialog')).toBeInTheDocument(),
    );
  });

  it('broken image shows placeholder and click does NOT open lightbox', async () => {
    useAppStore.setState({ activeSources: [IMAGE_SOURCE] });
    render(<SourceSidebar />);
    const img = screen.getByRole('img', { name: IMAGE_SOURCE.fileName });
    // Trigger image error
    fireEvent.error(img);
    // Placeholder should be visible
    await waitFor(() =>
      expect(screen.getByText(/unavailable/i)).toBeInTheDocument(),
    );
    // No button role on the broken thumbnail
    expect(
      screen.queryByRole('button', { name: /view/i }),
    ).toBeNull();
    // No lightbox opened
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('shows "Showing top 20 sources" label when activeSources > 20', () => {
    const sources = Array.from({ length: 25 }, (_, i) => ({
      ...TEXT_SOURCE,
      fileName: `file_${i}.pdf`,
      page: i + 1,
    }));
    useAppStore.setState({ activeSources: sources });
    render(<SourceSidebar />);
    expect(screen.getByText(/showing top 20 sources/i)).toBeInTheDocument();
    // Only 20 "Page N" entries
    const pageLabels = screen.getAllByText(/^Page \d+$/);
    expect(pageLabels).toHaveLength(20);
  });

  it('matching activeCitation applies ring-yellow-400 to the card', async () => {
    useAppStore.setState({
      activeSources: [TEXT_SOURCE],
      activeCitation: 'chest/pa_view.pdf, page 3',
    });
    const { container } = render(<SourceSidebar />);
    await waitFor(() => {
      const cards = container.querySelectorAll('.ring-yellow-400');
      expect(cards.length).toBeGreaterThan(0);
    });
  });

  it('highlight ring removed after 1.5s with fake timers', async () => {
    vi.useFakeTimers();
    useAppStore.setState({
      activeSources: [TEXT_SOURCE],
      activeCitation: 'chest/pa_view.pdf, page 3',
    });
    const { container } = render(<SourceSidebar />);

    // Highlight should appear
    await waitFor(() => {
      expect(container.querySelector('.ring-yellow-400')).not.toBeNull();
    });

    // Advance timers past the 1.5s duration
    act(() => {
      vi.advanceTimersByTime(1500);
    });

    await waitFor(() => {
      expect(container.querySelector('.ring-yellow-400')).toBeNull();
    });

    vi.useRealTimers();
  });

  it('non-matching activeCitation applies no highlight', () => {
    useAppStore.setState({
      activeSources: [TEXT_SOURCE],
      activeCitation: 'other/file.pdf, page 1',
    });
    const { container } = render(<SourceSidebar />);
    expect(container.querySelector('.ring-yellow-400')).toBeNull();
  });

  it('aria-live region text is set when activeCitation matches', async () => {
    useAppStore.setState({
      activeSources: [TEXT_SOURCE],
      activeCitation: 'chest/pa_view.pdf, page 3',
    });
    render(<SourceSidebar />);
    await waitFor(() => {
      const liveRegion = document.querySelector('[aria-live="polite"]');
      expect(liveRegion?.textContent).toContain('chest/pa_view.pdf, page 3');
    });
  });

  it('activeSources change resets highlighted index', async () => {
    vi.useFakeTimers();
    useAppStore.setState({
      activeSources: [TEXT_SOURCE],
      activeCitation: 'chest/pa_view.pdf, page 3',
    });
    const { container } = render(<SourceSidebar />);

    // Confirm highlight appears
    await waitFor(() => {
      expect(container.querySelector('.ring-yellow-400')).not.toBeNull();
    });

    // Replace sources → highlight should clear immediately
    act(() => {
      useAppStore.setState({ activeSources: [{ ...TEXT_SOURCE, fileName: 'new.pdf' }] });
    });

    await waitFor(() => {
      expect(container.querySelector('.ring-yellow-400')).toBeNull();
    });

    vi.useRealTimers();
  });
});
