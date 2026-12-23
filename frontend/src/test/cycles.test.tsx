import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from '../context/AuthContext';
import { CycleCard } from '../features/cycles/CycleCard';
import { CycleEmptyState } from '../features/cycles/CycleEmptyState';
import { CycleForm } from '../features/cycles/CycleForm';
import { CycleHistory } from '../features/cycles/CycleHistory';
import { DashboardPage } from '../pages/DashboardPage';
import { cycleFormSchema } from '../features/cycles/cycle.types';
import { createCycle, getCycles, updateCycle, deleteCycle } from '../api/cycles';
import { setStoredToken } from '../api/client';
import type { Cycle } from '../types/cycles';

const mockUserId = '11111111-1111-1111-1111-111111111111';

const mockCycles: Cycle[] = [
  {
    id: 'c1',
    user_id: mockUserId,
    cycle_number: 1,
    cycle_length: 28.0,
    ovulation_day: 14.0,
    menses_length: 5.0,
    start_date: '2026-01-01',
    created_at: '2026-01-29T10:00:00Z',
    updated_at: '2026-01-29T10:00:00Z',
  },
  {
    id: 'c2',
    user_id: mockUserId,
    cycle_number: 2,
    cycle_length: 30.5,
    ovulation_day: 16.0,
    menses_length: null,
    start_date: '2026-01-29',
    created_at: '2026-03-01T10:00:00Z',
    updated_at: '2026-03-01T10:00:00Z',
  },
];

function createTestQueryClient() {
  const qc = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        staleTime: 0,
        gcTime: 0,
      },
    },
  });
  qc.setQueryData(['currentUser'], {
    id: mockUserId,
    email: 'user@example.com',
    created_at: '2026-01-01T00:00:00Z',
  });
  return qc;
}

function renderWithProviders(
  ui: React.ReactElement,
  {
    queryClient = createTestQueryClient(),
    initialEntries = ['/dashboard'],
  }: { queryClient?: QueryClient; initialEntries?: string[] } = {}
) {
  return render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

describe('Cycle API Client', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it('createCycle sends POST to /api/v1/cycles with Authorization header and payload', async () => {
    setStoredToken('test-token-jwt');

    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 201,
      json: async () => mockCycles[0],
    });
    vi.stubGlobal('fetch', mockFetch);

    const payload = {
      user_id: mockUserId,
      cycle_number: 1,
      cycle_length: 28.0,
      ovulation_day: 14.0,
      menses_length: 5.0,
      start_date: '2026-01-01',
    };

    const result = await createCycle(payload);

    expect(mockFetch).toHaveBeenCalledTimes(1);
    const [url, init] = mockFetch.mock.calls[0];
    expect(url).toContain('/api/v1/cycles');
    expect(init.method).toBe('POST');
    expect(init.headers['Authorization']).toBe('Bearer test-token-jwt');
    expect(JSON.parse(init.body as string)).toEqual(payload);
    expect(result.cycle_number).toBe(1);
  });

  it('getCycles sends GET to /api/v1/cycles/{userId} with Authorization header', async () => {
    setStoredToken('test-token-jwt');

    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => mockCycles,
    });
    vi.stubGlobal('fetch', mockFetch);

    const result = await getCycles(mockUserId);

    expect(mockFetch).toHaveBeenCalledTimes(1);
    const [url, init] = mockFetch.mock.calls[0];
    expect(url).toContain(`/api/v1/cycles/${mockUserId}`);
    expect(init.method).toBe('GET');
    expect(init.headers['Authorization']).toBe('Bearer test-token-jwt');
    expect(result.length).toBe(2);
  });

  it('updateCycle sends PUT to /api/v1/cycles/{cycleId} with Authorization and payload', async () => {
    setStoredToken('test-token-jwt');

    const updatedCycle = { ...mockCycles[0], cycle_length: 30.0 };
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => updatedCycle,
    });
    vi.stubGlobal('fetch', mockFetch);

    const updatePayload = { cycle_length: 30.0 };
    const result = await updateCycle('c1', updatePayload);

    expect(mockFetch).toHaveBeenCalledTimes(1);
    const [url, init] = mockFetch.mock.calls[0];
    expect(url).toContain('/api/v1/cycles/c1');
    expect(init.method).toBe('PUT');
    expect(init.headers['Authorization']).toBe('Bearer test-token-jwt');
    expect(JSON.parse(init.body as string)).toEqual(updatePayload);
    expect(result.cycle_length).toBe(30.0);
  });

  it('deleteCycle sends DELETE to /api/v1/cycles/{cycleId} with Authorization', async () => {
    setStoredToken('test-token-jwt');

    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 204,
      json: async () => ({}),
    });
    vi.stubGlobal('fetch', mockFetch);

    await deleteCycle('c1');

    expect(mockFetch).toHaveBeenCalledTimes(1);
    const [url, init] = mockFetch.mock.calls[0];
    expect(url).toContain('/api/v1/cycles/c1');
    expect(init.method).toBe('DELETE');
    expect(init.headers['Authorization']).toBe('Bearer test-token-jwt');
  });
});

describe('Cycle Zod Validation Schema', () => {
  it('validates a correct cycle payload', () => {
    const valid = cycleFormSchema.safeParse({
      cycle_number: 1,
      cycle_length: 28.0,
      ovulation_day: 14.0,
      menses_length: 5.0,
      start_date: '2026-01-01',
    });
    expect(valid.success).toBe(true);
  });

  it('rejects invalid cycle length outside 14.0 - 70.0 days', () => {
    const tooShort = cycleFormSchema.safeParse({
      cycle_number: 1,
      cycle_length: 12.0,
    });
    expect(tooShort.success).toBe(false);

    const tooLong = cycleFormSchema.safeParse({
      cycle_number: 1,
      cycle_length: 75.0,
    });
    expect(tooLong.success).toBe(false);
  });

  it('rejects cycle number <= 0 or non-integer', () => {
    const zero = cycleFormSchema.safeParse({
      cycle_number: 0,
      cycle_length: 28.0,
    });
    expect(zero.success).toBe(false);

    const floatNum = cycleFormSchema.safeParse({
      cycle_number: 1.5,
      cycle_length: 28.0,
    });
    expect(floatNum.success).toBe(false);
  });

  it('rejects ovulation day less than 5.0 days', () => {
    const earlyOv = cycleFormSchema.safeParse({
      cycle_number: 1,
      cycle_length: 28.0,
      ovulation_day: 3.0,
    });
    expect(earlyOv.success).toBe(false);
  });

  it('rejects ovulation day not separated by at least 1.0 day before cycle end', () => {
    const noSeparation = cycleFormSchema.safeParse({
      cycle_number: 1,
      cycle_length: 28.0,
      ovulation_day: 27.5,
    });
    expect(noSeparation.success).toBe(false);
  });

  it('allows empty/null optional fields', () => {
    const emptyOptionals = cycleFormSchema.safeParse({
      cycle_number: '2',
      cycle_length: '29.5',
      ovulation_day: '',
      menses_length: '',
      start_date: '',
    });
    expect(emptyOptionals.success).toBe(true);
  });
});

describe('CycleCard Component', () => {
  it('renders completed cycle observation details correctly', () => {
    render(<CycleCard cycle={mockCycles[0]} />);

    expect(screen.getByText('Cycle #1')).toBeInTheDocument();
    expect(screen.getByText('Completed')).toBeInTheDocument();
    expect(screen.getByText('28')).toBeInTheDocument();
    expect(screen.getByText('Est. ovulation: Day 14')).toBeInTheDocument();
    expect(screen.getByText('Menses: 5 days')).toBeInTheDocument();
    expect(screen.getByText(/Onset: 2026-01-01/)).toBeInTheDocument();
  });

  it('renders neutral placeholder text when optional fields are absent', () => {
    render(<CycleCard cycle={mockCycles[1]} />);

    expect(screen.getByText('Cycle #2')).toBeInTheDocument();
    expect(screen.getByText('30.5')).toBeInTheDocument();
    expect(screen.getByText('Menses: Not logged')).toBeInTheDocument();
  });

  it('renders edit and delete buttons and triggers callbacks when clicked', () => {
    const onEdit = vi.fn();
    const onDelete = vi.fn();
    render(<CycleCard cycle={mockCycles[0]} onEdit={onEdit} onDelete={onDelete} />);

    const editBtn = screen.getByRole('button', { name: /Edit/i });
    const deleteBtn = screen.getByRole('button', { name: /Delete/i });

    expect(editBtn).toBeInTheDocument();
    expect(deleteBtn).toBeInTheDocument();

    fireEvent.click(editBtn);
    expect(onEdit).toHaveBeenCalledWith(mockCycles[0]);

    fireEvent.click(deleteBtn);
    expect(onDelete).toHaveBeenCalledWith(mockCycles[0]);
  });
});

describe('CycleEmptyState Component', () => {
  it('displays empty message and triggers onAddCycle action', () => {
    const onAddCycle = vi.fn();
    render(<CycleEmptyState onAddCycle={onAddCycle} />);

    expect(screen.getByText('No completed cycles yet.')).toBeInTheDocument();
    expect(
      screen.getByText(/Mark two or more period starts on the interactive calendar above/i)
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Record First Cycle/i }));
    expect(onAddCycle).toHaveBeenCalledTimes(1);
  });
});

describe('CycleForm Component', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    setStoredToken('test-token-jwt');
  });

  it('renders inputs with suggested cycle number', () => {
    // Mock authenticated user for useAuth
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ id: mockUserId, email: 'user@example.com' }),
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(
      <CycleForm
        existingCycles={mockCycles}
        onSuccess={vi.fn()}
        onCancel={vi.fn()}
      />
    );

    // Max cycle number is 2, so suggested next is 3
    const cycleNumInput = screen.getByLabelText(/Cycle number/i) as HTMLInputElement;
    expect(cycleNumInput.value).toBe('3');
    expect(screen.getByLabelText(/Cycle duration/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Estimated ovulation day/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Menses duration/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Cycle onset date/i)).toBeInTheDocument();
  });

  it('warns about duplicate cycle number client-side', async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ id: mockUserId, email: 'user@example.com' }),
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(
      <CycleForm
        existingCycles={mockCycles}
        onSuccess={vi.fn()}
      />
    );

    // Change cycle number to 1 which already exists in mockCycles
    fireEvent.change(screen.getByLabelText(/Cycle number/i), {
      target: { value: '1' },
    });

    fireEvent.click(screen.getByRole('button', { name: /Save Completed Cycle/i }));

    await waitFor(() => {
      expect(screen.getByText('Cycle #1 is already in your history.')).toBeInTheDocument();
    });
  });

  it('handles backend 409 conflict error cleanly', async () => {
    const mockFetch = vi.fn().mockResolvedValueOnce({
      ok: false,
      status: 409,
      statusText: 'Conflict',
      json: async () => ({ detail: "Cycle number 3 already exists for user." }),
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(
      <CycleForm
        existingCycles={mockCycles}
        onSuccess={vi.fn()}
      />
    );

    fireEvent.click(screen.getByRole('button', { name: /Save Completed Cycle/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/Cycle #3 has already been logged\. Please choose a different cycle number\./i)
      ).toBeInTheDocument();
    });
  });

  it('submits valid cycle data and invokes onSuccess', async () => {
    const onSuccess = vi.fn();
    const mockFetch = vi.fn().mockResolvedValueOnce({
      ok: true,
      status: 201,
      json: async () => ({
        id: 'new-c3',
        user_id: mockUserId,
        cycle_number: 3,
        cycle_length: 29.0,
        ovulation_day: 15.0,
        menses_length: null,
        start_date: null,
        created_at: '2026-03-30T10:00:00Z',
        updated_at: '2026-03-30T10:00:00Z',
      }),
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(
      <CycleForm
        existingCycles={mockCycles}
        onSuccess={onSuccess}
      />
    );

    fireEvent.change(screen.getByLabelText(/Cycle duration/i), {
      target: { value: '29.0' },
    });
    fireEvent.change(screen.getByLabelText(/Estimated ovulation day/i), {
      target: { value: '15.0' },
    });

    fireEvent.click(screen.getByRole('button', { name: /Save Completed Cycle/i }));

    await waitFor(() => {
      expect(onSuccess).toHaveBeenCalledTimes(1);
    });
  });
});

describe('CycleHistory Integration', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    setStoredToken('test-token-jwt');
  });

  it('renders loading state then displays empty state when no cycles exist', async () => {
    const mockFetch = vi.fn().mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => [],
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(<CycleHistory />);

    await waitFor(() => {
      expect(screen.getByText('No completed cycles yet.')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Record First Cycle/i })).toBeInTheDocument();
    });
  });

  it('renders returned cycle records in chronological order', async () => {
    const mockFetch = vi.fn().mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => mockCycles,
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(<CycleHistory />);

    await waitFor(() => {
      expect(screen.getByText('2 cycles recorded')).toBeInTheDocument();
      expect(screen.getByText('Cycle #1')).toBeInTheDocument();
      expect(screen.getByText('Cycle #2')).toBeInTheDocument();
    });
  });

  it('renders error state and retry button when fetching cycles fails', async () => {
    const mockFetch = vi.fn().mockResolvedValueOnce({
      ok: false,
      status: 500,
      statusText: 'Internal Server Error',
      json: async () => ({ detail: 'Database connection failed' }),
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(<CycleHistory />);

    await waitFor(() => {
      expect(screen.getByText('Unable to load cycle observations')).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Retry/i })).toBeInTheDocument();
    });
  });

  it('clicking Add Completed Cycle opens CycleForm', async () => {
    const mockFetch = vi.fn().mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: async () => mockCycles,
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(<CycleHistory />);

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Add Completed Cycle/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Add Completed Cycle/i }));

    expect(screen.getByText('Record Completed Menstrual Cycle')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Save Completed Cycle/i })).toBeInTheDocument();
  });
});

describe('Dashboard Integration with Cycle History', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    setStoredToken('test-token-jwt');
  });

  it('renders calendar-first dashboard with interactive calendar and recent completed cycles', async () => {
    const mockFetch = vi.fn().mockImplementation((url: string) => {
      const u = String(url);
      if (u.includes('/periods')) {
        return Promise.resolve({ ok: true, status: 200, json: async () => [] });
      }
      if (u.includes('/cycles')) {
        return Promise.resolve({ ok: true, status: 200, json: async () => mockCycles });
      }
      if (u.includes('/predictions')) {
        return Promise.resolve({ ok: true, status: 200, json: async () => [] });
      }
      return Promise.resolve({ ok: true, status: 200, json: async () => [] });
    });
    vi.stubGlobal('fetch', mockFetch);

    renderWithProviders(<DashboardPage />);

    await waitFor(() => {
      expect(screen.getByText(/Welcome back/i)).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /Open Calendar/i })).toBeInTheDocument();
      expect(screen.getByText('Recent Cycles')).toBeInTheDocument();
      expect(screen.getByText('Cycle #1')).toBeInTheDocument();
    });
  });
});
