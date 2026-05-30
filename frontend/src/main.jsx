import React from 'react';
import ReactDOM from 'react-dom/client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import App from './App.jsx';
import './index.css';

/**
 * TanStack Query v5 client (US_027, AC-5).
 *
 * defaultOptions:
 *   staleTime: 0              — every mount triggers a fresh fetch (polling architecture)
 *   refetchOnWindowFocus: false — suppress automatic refetch on tab focus
 *
 * Components that read cached data without polling should override locally:
 *   useQuery({ ..., staleTime: Infinity })
 */
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 0,
      refetchOnWindowFocus: false,
    },
  },
});

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>
  </React.StrictMode>,
);
