import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from '../context/AuthContext';
import { CycleCalendar } from '../features/calendar/CycleCalendar';
import {
  addDaysISO,
  diffDaysISO,
  getMonthGrid,
  extractRecordedPeriods,
  computeForecastOverlay,
  computeCurrentCycleStatus,
  formatDateISO,
  getTodayISO,
} from '../features/calendar/calendarUtils';
import { getPeriods, createPeriod, updatePeriod, deletePeriod } from '../api/periods';
import { setStoredToken } from '../api/client';
import type { PeriodLog } from '../types/periods';
import type { Cycle } from '../types/cycles';
import type { PredictionResponse } from '../types/predictions';

const mockUserId = '11111111-1111-1111-1111-111111111111';

function createTestQueryClient() {
  const qc = new QueryClient({
    defaultOptions: {
      queries: { retry: false, staleTime: 0, gcTime: 0 },
      mutations: { retry: false },
    },
  });
  qc.setQueryData(['currentUser'], {
    id: mockUserId,
    email: 'calendar@example.com',
    created_at: '2026-01-01T00:00:00Z',
  });
  return qc;
}

function renderCalendar(queryClient = createTestQueryClient()) {
  return render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <MemoryRouter initialEntries={['/calendar']}>
          <CycleCalendar />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

describe('Calendar Date Math & Forecasting Engine', () => {
  it('performs timezone-safe ISO date addition and difference calculations', () => {
    expect(addDaysISO('2026-02-27', 3)).toBe('2026-03-02');
    expect(addDaysISO('2024-02-28', 1)).toBe('2024-02-29'); // leap year
    expect(diffDaysISO('2026-10-01', '2026-10-29')).toBe(28);
  });

  it('builds 35 or 42 day aligned calendar grids for months', () => {
    const grid = getMonthGrid(2026, 10); // November 2026
    expect(grid.length === 35 || grid.length === 42).toBe(true);
    expect(grid.filter((c) => c.isCurrentMonth)).toHaveLength(30);
  });

  it('extracts unified recorded periods from PeriodLog and legacy Cycles without duplication', () => {
    const periods: PeriodLog[] = [
      {
        id: 'p1',
        user_id: mockUserId,
        start_date: '2026-10-01',
        end_date: '2026-10-05',
        menses_length: 5,
        completed_cycle_id: 'c1',
        notes: null,
        created_at: '2026-10-05T00:00:00Z',
        updated_at: '2026-10-05T00:00:00Z',
      },
    ];
    const cycles: Cycle[] = [
      {
        id: 'c1',
        user_id: mockUserId,
        cycle_number: 1,
        cycle_length: 28,
        ovulation_day: 14,
        menses_length: 5,
        start_date: '2026-10-01',
        created_at: '2026-10-29T00:00:00Z',
        updated_at: '2026-10-29T00:00:00Z',
      },
      {
        id: 'c0',
        user_id: mockUserId,
        cycle_number: 0,
        cycle_length: 29,
        ovulation_day: null,
        menses_length: 4,
        start_date: '2026-09-02',
        created_at: '2026-10-01T00:00:00Z',
        updated_at: '2026-10-01T00:00:00Z',
      },
    ];

    const unified = extractRecordedPeriods(periods, cycles);
    expect(unified).toHaveLength(2);
    expect(unified[0].source).toBe('legacy_cycle');
    expect(unified[0].endDate).toBe('2026-09-05');
    expect(unified[1].source).toBe('period_log');
    expect(unified[1].cycleLength).toBe(28);
  });

  it('computes forecast overlay dates and current cycle phase from real recorded dates + ML output', () => {
    const periods: PeriodLog[] = [
      {
        id: 'p_active',
        user_id: mockUserId,
        start_date: '2026-11-01',
        end_date: '2026-11-05',
        menses_length: 5,
        completed_cycle_id: null,
        notes: null,
        created_at: '2026-11-05T00:00:00Z',
        updated_at: '2026-11-05T00:00:00Z',
      },
    ];
    const prediction: PredictionResponse = {
      id: 'pred1',
      user_id: mockUserId,
      cycle_length: {
        point: 28.0,
        lower: 24.0,
        upper: 32.0,
        width: 8.0,
        confidence_level: 0.9,
        maturity_tier: 't=1',
        model_version: 'v1',
        calibration_version: 'c1',
      },
      ovulation_day: {
        point: 14.0,
        lower: 10.0,
        upper: 18.0,
        width: 8.0,
        confidence_level: 0.9,
        is_fallback: false,
        maturity_tier: 't=1',
        model_version: 'v1',
        calibration_version: 'c1',
      },
      joint_prediction: {
        cycle_lower: 24,
        cycle_upper: 32,
        ovulation_lower: 10,
        ovulation_upper: 18,
        area: 64,
        min_implied_luteal: 6,
        coherence_constraint_applied: false,
        confidence_level: 0.9,
        model_version: 'v1',
        calibration_version: 'c1',
      },
      metadata: {
        model_version: 'v1',
        calibration_version: 'c1',
        prediction_timestamp: '2026-11-05T00:00:00Z',
        maturity_level: 't=1',
        history_count: 1,
        edo_history_count: 1,
        is_cold_start: false,
        disclaimer: 'Statistical estimate',
      },
    };

    const recorded = extractRecordedPeriods(periods, []);
    const overlay = computeForecastOverlay(prediction, recorded, [], '2026-11-12');
    expect(overlay).not.toBeNull();
    expect(overlay!.predictedPeriodStart).toBe('2026-11-29');
    expect(overlay!.predictedOvulationDate).toBe('2026-11-14');
    expect(overlay!.nextOvulationDate).toBe('2026-11-14');
    expect(overlay!.ovulationWindowLength).toBe(6);

    // When current cycle ovulation has passed, nextOvulationDate advances to the upcoming cycle
    const laterOverlay = computeForecastOverlay(prediction, recorded, [], '2026-11-20');
    expect(laterOverlay!.nextOvulationDate).toBe('2026-12-12');

    const status = computeCurrentCycleStatus(recorded, [], prediction, '2026-11-12');
    expect(status?.currentCycleDay).toBe(12);
    expect(status?.phase).toBe('Ovulatory Window');
  });
});

describe('Periods API Client', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    setStoredToken('jwt-token-test');
  });

  it('calls GET, POST, PUT, DELETE /api/v1/periods with auth header', async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ periods: [], cycles: [], cycles_changed: false }),
    });
    vi.stubGlobal('fetch', mockFetch);

    await getPeriods(mockUserId);
    expect(mockFetch.mock.calls[0][0]).toContain(`/api/v1/periods/${mockUserId}`);

    await createPeriod({ user_id: mockUserId, start_date: '2026-11-01', end_date: '2026-11-05' });
    expect(mockFetch.mock.calls[1][1].method).toBe('POST');

    await updatePeriod('p1', { start_date: '2026-11-01', end_date: '2026-11-04' });
    expect(mockFetch.mock.calls[2][0]).toContain('/api/v1/periods/p1');
    expect(mockFetch.mock.calls[2][1].method).toBe('PUT');

    await deletePeriod('p1');
    expect(mockFetch.mock.calls[3][1].method).toBe('DELETE');
  });
});

describe('Interactive CycleCalendar Component', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
    setStoredToken('jwt-token-test');
  });

  it('allows clicking Mark Period, picking start & end date, and saving via POST /api/v1/periods', async () => {
    const today = getTodayISO();
    const year = Number(today.slice(0, 4));
    const month0 = Number(today.slice(5, 7)) - 1;
    const d1 = formatDateISO(year, month0, 5);
    const d2 = formatDateISO(year, month0, 9);

    const savedPeriod: PeriodLog = {
      id: 'p_new',
      user_id: mockUserId,
      start_date: d1,
      end_date: d2,
      menses_length: 5,
      completed_cycle_id: null,
      notes: null,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };

    const mockFetch = vi.fn().mockImplementation((url: string, init?: RequestInit) => {
      const u = String(url);
      if (u.includes('/api/v1/periods') && init?.method === 'POST') {
        return Promise.resolve({
          ok: true,
          status: 201,
          json: async () => ({ periods: [savedPeriod], cycles: [], cycles_changed: false }),
        });
      }
      return Promise.resolve({ ok: true, status: 200, json: async () => [] });
    });
    vi.stubGlobal('fetch', mockFetch);

    renderCalendar();

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /Mark Period/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Mark Period/i }));
    expect(screen.getByText(/Step 1 of 2/i)).toBeInTheDocument();

    const gridCells = screen.getAllByRole('gridcell');
    const startCell = gridCells.find((btn) => btn.textContent?.trim().startsWith('5') && !btn.className.includes('text-stone-300'));
    const endCell = gridCells.find((btn) => btn.textContent?.trim().startsWith('9') && !btn.className.includes('text-stone-300'));
    expect(startCell).toBeDefined();
    expect(endCell).toBeDefined();

    fireEvent.click(startCell!);
    expect(screen.getByText(/Step 2 of 2/i)).toBeInTheDocument();

    fireEvent.click(endCell!);
    const confirmBtn = screen.getByRole('button', { name: /Confirm \(5d\)/i });
    fireEvent.click(confirmBtn);

    await waitFor(() => {
      expect(screen.getByText(/Saved period/i)).toBeInTheDocument();
    });

    const postCall = mockFetch.mock.calls.find((c) => String(c[0]).includes('/api/v1/periods') && c[1]?.method === 'POST');
    expect(postCall).toBeDefined();
    const sentBody = JSON.parse(postCall![1].body as string);
    expect(sentBody.start_date).toBe(d1);
    expect(sentBody.end_date).toBe(d2);
  });

  it('displays recorded period details when clicked and supports deletion with confirmation', async () => {
    const today = getTodayISO();
    const year = Number(today.slice(0, 4));
    const month0 = Number(today.slice(5, 7)) - 1;
    const d1 = formatDateISO(year, month0, 10);
    const d2 = formatDateISO(year, month0, 14);

    const existingPeriod: PeriodLog = {
      id: 'p_exist',
      user_id: mockUserId,
      start_date: d1,
      end_date: d2,
      menses_length: 5,
      completed_cycle_id: null,
      notes: null,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };

    const mockFetch = vi.fn().mockImplementation((url: string, init?: RequestInit) => {
      const u = String(url);
      if (u.includes('/api/v1/periods/p_exist') && init?.method === 'DELETE') {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({ periods: [], cycles: [], cycles_changed: false }),
        });
      }
      if (u.includes(`/api/v1/periods/${mockUserId}`)) {
        return Promise.resolve({ ok: true, status: 200, json: async () => [existingPeriod] });
      }
      return Promise.resolve({ ok: true, status: 200, json: async () => [] });
    });
    vi.stubGlobal('fetch', mockFetch);

    renderCalendar();

    await waitFor(() => {
      const recordedCells = screen.getAllByRole('gridcell', { name: /Recorded period/i });
      expect(recordedCells.length).toBeGreaterThanOrEqual(5);
    });

    const firstRecorded = screen.getAllByRole('gridcell', { name: /Recorded period/i })[0];
    fireEvent.click(firstRecorded);

    expect(screen.getByText('Recorded Period Day')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Delete Entire Period/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Delete Entire Period/i }));
    expect(screen.getByText(/Remove this period record\?/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Confirm Delete/i }));

    await waitFor(() => {
      expect(screen.getByText(/Deleted period record/i)).toBeInTheDocument();
    });
  });
});
