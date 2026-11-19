import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from '../context/AuthContext';
import { ProtectedRoute } from '../router/ProtectedRoute';
import { PublicRoute } from '../router/PublicRoute';
import { RootRedirect } from '../router/RootRedirect';
import { LoginForm } from '../features/auth/LoginForm';
import { RegisterForm } from '../features/auth/RegisterForm';
import { LoginPage } from '../pages/LoginPage';
import { RegisterPage } from '../pages/RegisterPage';
import { DashboardPage } from '../pages/DashboardPage';
import { AppLayout } from '../components/layout/AppLayout';
import { loginSchema, registerSchema } from '../features/auth/auth.types';
import { setStoredToken, getStoredToken, clearStoredToken } from '../api/client';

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

const renderWithProviders = (
  ui: React.ReactElement,
  {
    initialEntries = ['/'],
    queryClient = createTestQueryClient(),
  }: { initialEntries?: string[]; queryClient?: QueryClient } = {}
) => {
  return render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
};

describe('Zod Form Validation Schemas', () => {
  it('validates login schema correctly', () => {
    expect(loginSchema.safeParse({ email: 'bad-email', password: '123' }).success).toBe(false);
    expect(loginSchema.safeParse({ email: '', password: '123' }).success).toBe(false);
    expect(loginSchema.safeParse({ email: 'user@example.com', password: '' }).success).toBe(false);
    expect(loginSchema.safeParse({ email: 'user@example.com', password: 'validPassword' }).success).toBe(true);
  });

  it('validates register schema: minimum 8 characters and matching password', () => {
    // Too short password
    const shortPass = registerSchema.safeParse({
      email: 'user@example.com',
      password: 'short',
      confirmPassword: 'short',
    });
    expect(shortPass.success).toBe(false);

    // Password mismatch
    const mismatch = registerSchema.safeParse({
      email: 'user@example.com',
      password: 'password123',
      confirmPassword: 'password456',
    });
    expect(mismatch.success).toBe(false);
    if (!mismatch.success) {
      expect(mismatch.error.issues[0].message).toBe('Passwords do not match');
    }

    // Valid registration
    const valid = registerSchema.safeParse({
      email: 'user@example.com',
      password: 'validPassword123',
      confirmPassword: 'validPassword123',
    });
    expect(valid.success).toBe(true);
  });
});

describe('LoginForm Component', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it('renders email and password inputs with submit button', () => {
    renderWithProviders(<LoginForm />, { initialEntries: ['/login'] });

    expect(screen.getByLabelText(/email address/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/^password/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /sign in/i })).toBeInTheDocument();
  });

  it('validates empty inputs on submit without calling API', async () => {
    const mockFetch = vi.fn();
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(<LoginForm />, { initialEntries: ['/login'] });

    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByText(/please enter a valid email address/i)).toBeInTheDocument();
    });
    expect(mockFetch).not.toHaveBeenCalled();
  });

  it('handles invalid credentials (HTTP 401) cleanly', async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      statusText: 'Unauthorized',
      json: async () => ({ detail: 'Incorrect email or password.' }),
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(<LoginForm />, { initialEntries: ['/login'] });

    fireEvent.change(screen.getByLabelText(/email address/i), {
      target: { value: 'user@example.com' },
    });
    fireEvent.change(screen.getByLabelText(/^password/i), {
      target: { value: 'wrongPassword123' },
    });
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/invalid email or password\. please check your credentials\./i)
      ).toBeInTheDocument();
    });
  });

  it('submits successfully and stores access token', async () => {
    const mockFetch = vi.fn()
      // First call: login endpoint
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({
          access_token: 'test-token-12345',
          token_type: 'bearer',
        }),
      })
      // Second call: /auth/me to restore profile
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: async () => ({
          id: '11111111-1111-1111-1111-111111111111',
          email: 'user@example.com',
          created_at: '2026-09-20T12:00:00Z',
        }),
      });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(
      <Routes>
        <Route path="/login" element={<LoginForm />} />
        <Route path="/dashboard" element={<div>Mock Dashboard</div>} />
      </Routes>,
      { initialEntries: ['/login'] }
    );

    fireEvent.change(screen.getByLabelText(/email address/i), {
      target: { value: 'user@example.com' },
    });
    fireEvent.change(screen.getByLabelText(/^password/i), {
      target: { value: 'correctPassword123' },
    });
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));

    await waitFor(() => {
      expect(getStoredToken()).toBe('test-token-12345');
      expect(screen.getByText('Mock Dashboard')).toBeInTheDocument();
    });
  });
});

describe('RegisterForm Component', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it('catches password confirmation mismatch on submit', async () => {
    const mockFetch = vi.fn();
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(<RegisterForm />, { initialEntries: ['/register'] });

    fireEvent.change(screen.getByLabelText(/email address/i), {
      target: { value: 'newuser@example.com' },
    });
    fireEvent.change(screen.getByLabelText(/^password/i), {
      target: { value: 'securePass123' },
    });
    fireEvent.change(screen.getByLabelText(/confirm password/i), {
      target: { value: 'mismatchedPass456' },
    });
    fireEvent.click(screen.getByRole('button', { name: /create account/i }));

    await waitFor(() => {
      expect(screen.getByText(/passwords do not match/i)).toBeInTheDocument();
    });
    expect(mockFetch).not.toHaveBeenCalled();
  });

  it('handles duplicate email (HTTP 409) cleanly', async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 409,
      statusText: 'Conflict',
      json: async () => ({ detail: 'An account with this email address already exists.' }),
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(<RegisterForm />, { initialEntries: ['/register'] });

    fireEvent.change(screen.getByLabelText(/email address/i), {
      target: { value: 'existing@example.com' },
    });
    fireEvent.change(screen.getByLabelText(/^password/i), {
      target: { value: 'password123' },
    });
    fireEvent.change(screen.getByLabelText(/confirm password/i), {
      target: { value: 'password123' },
    });
    fireEvent.click(screen.getByRole('button', { name: /create account/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/an account with this email address already exists\./i)
      ).toBeInTheDocument();
    });
  });

  it('navigates to login on successful registration', async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 201,
      json: async () => ({
        id: '22222222-2222-2222-2222-222222222222',
        email: 'brandnew@example.com',
        created_at: '2026-09-20T12:00:00Z',
      }),
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(
      <Routes>
        <Route path="/register" element={<RegisterForm />} />
        <Route path="/login" element={<LoginPage />} />
      </Routes>,
      { initialEntries: ['/register'] }
    );

    fireEvent.change(screen.getByLabelText(/email address/i), {
      target: { value: 'brandnew@example.com' },
    });
    fireEvent.change(screen.getByLabelText(/^password/i), {
      target: { value: 'newSecurePassword123' },
    });
    fireEvent.change(screen.getByLabelText(/confirm password/i), {
      target: { value: 'newSecurePassword123' },
    });
    fireEvent.click(screen.getByRole('button', { name: /create account/i }));

    await waitFor(() => {
      expect(screen.getByText(/account created successfully\. please sign in\./i)).toBeInTheDocument();
    });
  });
});

describe('Authentication Session and Routing Flows', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it('restores authenticated user session from stored token and displays dashboard', async () => {
    setStoredToken('existing-valid-jwt');

    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        id: '99999999-9999-9999-9999-999999999999',
        email: 'authenticated@example.com',
        created_at: '2026-09-20T10:00:00Z',
      }),
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(
      <Routes>
        <Route element={<ProtectedRoute />}>
          <Route path="/dashboard" element={<DashboardPage />} />
        </Route>
        <Route path="/login" element={<div>Login Page</div>} />
      </Routes>,
      { initialEntries: ['/dashboard'] }
    );

    await waitFor(() => {
      expect(screen.getByText(/welcome back/i)).toBeInTheDocument();
      expect(screen.getAllByText('authenticated@example.com').length).toBeGreaterThanOrEqual(1);
    });
  });

  it('clears invalid/expired token and redirects to /login on 401 response', async () => {
    setStoredToken('invalid-expired-token');

    const mockFetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      statusText: 'Unauthorized',
      json: async () => ({ detail: 'Token expired or invalid' }),
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(
      <Routes>
        <Route element={<ProtectedRoute />}>
          <Route path="/dashboard" element={<DashboardPage />} />
        </Route>
        <Route path="/login" element={<div>Redirected Login Screen</div>} />
      </Routes>,
      { initialEntries: ['/dashboard'] }
    );

    await waitFor(() => {
      expect(screen.getByText('Redirected Login Screen')).toBeInTheDocument();
      expect(getStoredToken()).toBeNull();
    });
  });

  it('unauthenticated user accessing protected /dashboard is redirected to /login', async () => {
    clearStoredToken();

    renderWithProviders(
      <Routes>
        <Route element={<ProtectedRoute />}>
          <Route path="/dashboard" element={<DashboardPage />} />
        </Route>
        <Route path="/login" element={<div>Redirected to Login</div>} />
      </Routes>,
      { initialEntries: ['/dashboard'] }
    );

    await waitFor(() => {
      expect(screen.getByText('Redirected to Login')).toBeInTheDocument();
    });
  });

  it('authenticated user visiting /login or /register is redirected to /dashboard', async () => {
    setStoredToken('active-user-token');

    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        id: '33333333-3333-3333-3333-333333333333',
        email: 'active@example.com',
        created_at: '2026-09-20T10:00:00Z',
      }),
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(
      <Routes>
        <Route element={<PublicRoute />}>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
        </Route>
        <Route path="/dashboard" element={<div>Target Dashboard</div>} />
      </Routes>,
      { initialEntries: ['/login'] }
    );

    await waitFor(() => {
      expect(screen.getByText('Target Dashboard')).toBeInTheDocument();
    });
  });

  it('logout clears stored token and returns user to unauthenticated state', async () => {
    setStoredToken('user-to-logout');

    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        id: '44444444-4444-4444-4444-444444444444',
        email: 'logged_in@example.com',
        created_at: '2026-09-20T10:00:00Z',
      }),
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(
      <Routes>
        <Route element={<ProtectedRoute />}>
          <Route element={<AppLayout />}>
            <Route path="/dashboard" element={<DashboardPage />} />
          </Route>
        </Route>
        <Route path="/login" element={<div>Logged Out Login View</div>} />
      </Routes>,
      { initialEntries: ['/dashboard'] }
    );

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /log out/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /log out/i }));

    await waitFor(() => {
      expect(getStoredToken()).toBeNull();
      expect(screen.getByText('Logged Out Login View')).toBeInTheDocument();
    });
  });

  it('root path / redirects to /dashboard if authenticated', async () => {
    setStoredToken('active-token-root');

    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        id: '55555555-5555-5555-5555-555555555555',
        email: 'root@example.com',
        created_at: '2026-09-20T10:00:00Z',
      }),
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(
      <Routes>
        <Route path="/" element={<RootRedirect />} />
        <Route path="/dashboard" element={<div>Root Went To Dashboard</div>} />
        <Route path="/login" element={<div>Root Went To Login</div>} />
      </Routes>,
      { initialEntries: ['/'] }
    );

    await waitFor(() => {
      expect(screen.getByText('Root Went To Dashboard')).toBeInTheDocument();
    });
  });

  it('root path / redirects to /login if unauthenticated', async () => {
    clearStoredToken();

    renderWithProviders(
      <Routes>
        <Route path="/" element={<RootRedirect />} />
        <Route path="/dashboard" element={<div>Root Went To Dashboard</div>} />
        <Route path="/login" element={<div>Root Went To Login</div>} />
      </Routes>,
      { initialEntries: ['/'] }
    );

    await waitFor(() => {
      expect(screen.getByText('Root Went To Login')).toBeInTheDocument();
    });
  });
});
