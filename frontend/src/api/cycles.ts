/**
 * LUNA Cycle API Integration
 * Maps to backend /api/v1/cycles routes.
 */

import { apiClient } from './client';
import type { Cycle, CycleCreateRequest } from '../types/cycles';

export async function createCycle(data: CycleCreateRequest): Promise<Cycle> {
  return apiClient<Cycle>('/api/v1/cycles', {
    method: 'POST',
    body: JSON.stringify(data),
    requiresAuth: true,
  });
}

export async function getCycles(userId: string): Promise<Cycle[]> {
  return apiClient<Cycle[]>(`/api/v1/cycles/${userId}`, {
    method: 'GET',
    requiresAuth: true,
  });
}
