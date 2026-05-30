import React, { useEffect, useState } from 'react';
import ChatPanel from './components/ChatPanel';
import SourceSidebar from './components/SourceSidebar';
import DisclaimerBanner from './components/DisclaimerBanner';
import ModalityFilter from './components/ModalityFilter';
import FolderManager from './components/FolderManager';
import IngestionDashboard from './components/IngestionDashboard';
import ProviderSelector from './components/ProviderSelector';
import DarkModeToggle from './components/DarkModeToggle';
import { useIngestionPoll } from './hooks/useIngestionPoll';

const VIEWS = ['chat', 'folders', 'ingestion'];

export default function App() {
  // Start background polling of GET /ingest/status (US_030, AC-4)
  useIngestionPoll();

  const [activeView, setActiveView] = useState('chat');

  // Allow child components (e.g. IngestionDashboard empty state) to navigate views
  useEffect(() => {
    function handleNavigate(e) {
      if (VIEWS.includes(e.detail?.view)) setActiveView(e.detail.view);
    }
    window.addEventListener('rag:navigate', handleNavigate);
    return () => window.removeEventListener('rag:navigate', handleNavigate);
  }, []);

  return (
    <div className="flex flex-col h-screen bg-gray-50 dark:bg-gray-950">
      {/* Disclaimer banner — first in DOM (AC-3: first tab stop for screen readers) */}
      <DisclaimerBanner />

      {/* Header */}
      <header className="flex-shrink-0 px-6 py-3 border-b border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 flex items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <h1 className="text-xl font-bold text-gray-800 dark:text-gray-100">
            Radiology RAG
          </h1>
          {/* View tabs */}
          <nav aria-label="Main navigation" className="flex gap-1">
            {VIEWS.map((view) => (
              <button
                key={view}
                type="button"
                onClick={() => setActiveView(view)}
                aria-current={activeView === view ? 'page' : undefined}
                className={`
                  px-3 py-1 rounded-md text-sm font-medium capitalize
                  focus:outline-none focus:ring-2 focus:ring-blue-400
                  transition-colors
                  ${activeView === view
                    ? 'bg-blue-600 text-white'
                    : 'text-gray-600 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-800'
                  }
                `}
              >
                {view === 'chat' ? 'Chat' : view === 'folders' ? 'Folders' : 'Ingestion'}
              </button>
            ))}
          </nav>
        </div>

        {/* Modality filter — only relevant in chat view */}
        {activeView === 'chat' && <ModalityFilter />}

        {/* Right slot: provider selector + dark mode toggle (always visible, AC-6 edge case) */}
        <div className="flex items-center gap-2 ml-auto">
          <ProviderSelector />
          <DarkModeToggle />
        </div>
      </header>

      {/* ── Chat view ─────────────────────────────────────────────────────── */}
      {activeView === 'chat' && (
        <div className="flex flex-1 min-h-0 overflow-hidden">
          <main className="flex-1 min-w-0">
            <ChatPanel />
          </main>
          <aside className="w-80 flex-shrink-0 border-l border-gray-200 dark:border-gray-800 overflow-y-auto bg-white dark:bg-gray-900">
            <SourceSidebar />
          </aside>
        </div>
      )}

      {/* ── Folders view ──────────────────────────────────────────────────── */}
      {activeView === 'folders' && (
        <main className="flex-1 min-h-0 overflow-y-auto">
          <FolderManager />
        </main>
      )}

      {/* ── Ingestion view ────────────────────────────────────────────────── */}
      {activeView === 'ingestion' && (
        <main className="flex-1 min-h-0 overflow-y-auto">
          <IngestionDashboard />
        </main>
      )}
    </div>
  );
}




