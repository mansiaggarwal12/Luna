/**
 * LUNA Cycle API Integration
 * Maps to backend /api/v1/cycles routes.
 */

import { apiClient } from './client';
import type { Cycle, CycleCreateRequest, CycleUpdateRequest } from '../types/cycles';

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

export async function getCycle(cycleId: string): Promise<Cycle> {
  return apiClient<Cycle>(`/api/v1/cycles/single/${cycleId}`, {
    method: 'GET',
    requiresAuth: true,
  });
}

export async function updateCycle(cycleId: string, data: CycleUpdateRequest): Promise<Cycle> {
  return apiClient<Cycle>(`/api/v1/cycles/${cycleId}`, {
    method: 'PUT',
    body: JSON.stringify(data),
    requiresAuth: true,
  });
}

export async function deleteCycle(cycleId: string): Promise<void> {
  return apiClient<void>(`/api/v1/cycles/${cycleId}`, {
    method: 'DELETE',
    requiresAuth: true,
  });
}
