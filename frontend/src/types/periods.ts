/**
 * LUNA Calendar Period TypeScript Definitions
 * Aligned with backend/app/schemas/periods.py.
 */

import type { Cycle } from './cycles';

export interface PeriodLog {
  id: string;
  user_id: string;
  start_date: string;
  end_date: string;
  menses_length: number;
  completed_cycle_id: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface PeriodLogCreateRequest {
  user_id: string;
  start_date: string;
  end_date: string;
  notes?: string | null;
}

export interface PeriodLogUpdateRequest {
  start_date?: string;
  end_date?: string;
  notes?: string | null;
}

export interface PeriodSyncResponse {
  periods: PeriodLog[];
  cycles: Cycle[];
  cycles_changed: boolean;
}
