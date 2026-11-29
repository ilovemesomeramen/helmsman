import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { createBrowserRouter, RouterProvider } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import './styles.css';
import { Shell } from './components/Shell';
import { Dashboard } from './pages/Dashboard';
import { ExamIntro } from './pages/ExamIntro';
import { ExamRunner } from './pages/ExamRunner';
import { ExamResults } from './pages/ExamResults';
import { History } from './pages/History';
import { Practice } from './pages/Practice';

const router = createBrowserRouter([
  {
    element: <Shell />,
    children: [
      { path: '/', element: <Dashboard /> },
      { path: '/pruefung', element: <ExamIntro /> },
      { path: '/ueben', element: <Practice /> },
      { path: '/ergebnisse', element: <History /> },
    ],
  },
  // Focus mode: the exam and its evaluation run without the sidebar.
  { path: '/pruefung/:id', element: <ExamRunner /> },
  { path: '/pruefung/:id/ergebnis', element: <ExamResults /> },
  { path: '*', element: <Shell />, children: [{ path: '*', element: <p>Seite nicht gefunden.</p> }] },
]);

const queryClient = new QueryClient({ defaultOptions: { queries: { retry: 1 } } });

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
);
