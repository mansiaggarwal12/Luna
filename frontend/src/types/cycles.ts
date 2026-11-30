/**
 * LUNA Cycle TypeScript Definitions
 * Aligned with FastAPI backend schemas (backend/app/schemas/cycles.py).
 */

export interface CycleCreateRequest {
  user_id: string;
  cycle_number: number;
  cycle_length: number;
  ovulation_day?: number | null;
  menses_length?: number | null;
  start_date?: string | null;
}

export interface CycleUpdateRequest {
  cycle_number?: number;
  cycle_length?: number;
  ovulation_day?: number | null;
  menses_length?: number | null;
  start_date?: string | null;
}

export interface Cycle {
  id: string;
  user_id: string;
  cycle_number: number;
  cycle_length: number;
  ovulation_day: number | null;
  menses_length: number | null;
  start_date: string | null;
  created_at: string;
  updated_at: string;
}
