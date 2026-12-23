/**
 * LUNA Calendar Periods API Endpoints
 * Maps to backend /api/v1/periods routes.
 */

import { apiClient } from './client';
import type {
  PeriodLog,
  PeriodLogCreateRequest,
  PeriodLogUpdateRequest,
  PeriodSyncResponse,
} from '../types/periods';

export async function getPeriods(userId: string): Promise<PeriodLog[]> {
  return apiClient<PeriodLog[]>(`/api/v1/periods/${userId}`, {
    method: 'GET',
    requiresAuth: true,
  });
}

export async function createPeriod(data: PeriodLogCreateRequest): Promise<PeriodSyncResponse> {
  return apiClient<PeriodSyncResponse>('/api/v1/periods', {
    method: 'POST',
    body: JSON.stringify(data),
    requiresAuth: true,
  });
}

export async function updatePeriod(
  periodId: string,
  data: PeriodLogUpdateRequest
): Promise<PeriodSyncResponse> {
  return apiClient<PeriodSyncResponse>(`/api/v1/periods/${periodId}`, {
    method: 'PUT',
    body: JSON.stringify(data),
    requiresAuth: true,
  });
}

export async function deletePeriod(periodId: string): Promise<PeriodSyncResponse> {
  return apiClient<PeriodSyncResponse>(`/api/v1/periods/${periodId}`, {
    method: 'DELETE',
    requiresAuth: true,
  });
}
