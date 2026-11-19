/**
 * LUNA Authentication API Endpoints
 * Maps to backend /api/v1/auth routes.
 */

import { apiClient, clearStoredToken, setStoredToken } from './client';
import type { LoginRequest, RegisterRequest, TokenResponse, User } from '../types/auth';

export async function register(data: RegisterRequest): Promise<User> {
  return apiClient<User>('/api/v1/auth/register', {
    method: 'POST',
    body: JSON.stringify(data),
    requiresAuth: false,
  });
}

export async function login(data: LoginRequest): Promise<TokenResponse> {
  const response = await apiClient<TokenResponse>('/api/v1/auth/login', {
    method: 'POST',
    body: JSON.stringify(data),
    requiresAuth: false,
  });

  if (response.access_token) {
    setStoredToken(response.access_token);
  }

  return response;
}

export async function getCurrentUser(): Promise<User> {
  return apiClient<User>('/api/v1/auth/me', {
    method: 'GET',
    requiresAuth: true,
  });
}

export function logout(): void {
  clearStoredToken();
}
