import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from '../context/AuthContext';
import { ThemeProvider } from '../context/ThemeContext';
import { ProtectedRoute } from '../router/ProtectedRoute';
import { AppLayout } from '../components/layout/AppLayout';
import { DashboardPage } from '../pages/DashboardPage';
import { CalendarPage } from '../pages/CalendarPage';
import { CyclesPage } from '../pages/CyclesPage';
import { PredictionsPage } from '../pages/PredictionsPage';
import { InsightsPage } from '../pages/InsightsPage';
import { EvaluationPage } from '../pages/EvaluationPage';
import { SettingsPage } from '../pages/SettingsPage';
import { AboutPage } from '../pages/AboutPage';
import { setStoredToken } from '../api/client';

function createTestQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        staleTime: 0,
        gcTime: 0,
      },
    },
  });
}

const renderRoute = (initialPath: string) => {
  const queryClient = createTestQueryClient();
  return render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ThemeProvider>
          <MemoryRouter initialEntries={[initialPath]}>
            <Routes>
              <Route element={<ProtectedRoute />}>
                <Route element={<AppLayout />}>
                  <Route path="/dashboard" element={<DashboardPage />} />
                  <Route path="/calendar" element={<CalendarPage />} />
                  <Route path="/cycles" element={<CyclesPage />} />
                  <Route path="/predictions" element={<PredictionsPage />} />
                  <Route path="/insights" element={<InsightsPage />} />
                  <Route path="/evaluation" element={<EvaluationPage />} />
                  <Route path="/settings" element={<SettingsPage />} />
                  <Route path="/about" element={<AboutPage />} />
                </Route>
              </Route>
              <Route path="/login" element={<div>Login View</div>} />
            </Routes>
          </MemoryRouter>
        </ThemeProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
};

describe('Frontend Navigation & Layout Audit', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    setStoredToken('audit-valid-jwt');

    const mockFetch = vi.fn().mockImplementation((url: string) => {
      const urlStr = String(url);
      if (urlStr.includes('/auth/me')) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({
            id: '11111111-2222-3333-4444-555555555555',
            email: 'audit_user@example.com',
            created_at: '2026-01-01T00:00:00Z',
          }),
        });
      }
      if (urlStr.includes('/cycles')) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => [],
        });
      }
      if (urlStr.includes('/predictions')) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => [],
        });
      }
      if (urlStr.includes('/evaluation')) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({
            evaluated_predictions_count: 0,
            cycle_mae: null,
            ovulation_mae: null,
            evaluations: [],
          }),
        });
      }
      return Promise.resolve({
        ok: true,
        status: 200,
        json: async () => ({}),
      });
    });

    vi.stubGlobal('fetch', mockFetch);
  });

  const routesToTest = [
    { path: '/dashboard', label: 'Dashboard' },
    { path: '/calendar', label: 'Calendar' },
    { path: '/cycles', label: 'Cycles' },
    { path: '/predictions', label: 'Predictions' },
    { path: '/insights', label: 'Insights' },
    { path: '/evaluation', label: 'Evaluation' },
    { path: '/settings', label: 'Settings' },
    { path: '/about', label: 'About' },
  ];

  routesToTest.forEach(({ path }) => {
    it(`renders exactly ONE navigation header on authenticated route: ${path}`, async () => {
      renderRoute(path);

      await waitFor(() => {
        // Assert header banner role is present exactly once
        const headers = screen.getAllByRole('banner');
        expect(headers).toHaveLength(1);
      });

      const header = screen.getByRole('banner');
      expect(header).toBeInTheDocument();

      // Verify the single navbar contains the brand logo link to /dashboard
      const brandLink = screen.getByLabelText(/luna dashboard home/i);
      expect(brandLink).toHaveAttribute('href', '/dashboard');

      // Query specifically within the Main Navigation container
      const nav = screen.getByRole('navigation', { name: /main navigation/i });
      expect(nav).toBeInTheDocument();

      expect(within(nav).getByRole('link', { name: /dashboard/i })).toHaveAttribute('href', '/dashboard');
      expect(within(nav).getByRole('link', { name: /calendar/i })).toHaveAttribute('href', '/calendar');
      expect(within(nav).getByRole('link', { name: /cycles/i })).toHaveAttribute('href', '/cycles');
      expect(within(nav).getByRole('link', { name: /insights/i })).toHaveAttribute('href', '/insights');
      expect(within(nav).queryByRole('link', { name: /predictions/i })).not.toBeInTheDocument();
      expect(within(nav).queryByRole('link', { name: /evaluation/i })).not.toBeInTheDocument();

      // Verify log out buttons exist (desktop and mobile accessible)
      const logoutButtons = screen.getAllByRole('button', { name: /log out/i });
      expect(logoutButtons.length).toBeGreaterThanOrEqual(1);
    });
  });
});
