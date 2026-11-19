/**
 * LUNA Authentication API Endpoints
 * Maps to backend /api/v1/auth routes.
 */

import { apiClient, clearStoredToken, setStoredToken, API_BASE_URL } from './client';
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

export async function refreshToken(): Promise<TokenResponse> {
  const response = await apiClient<TokenResponse>('/api/v1/auth/refresh', {
    method: 'POST',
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
  // Clear local token synchronously for instant UI responsiveness
  clearStoredToken();
  // Asynchronously notify backend to revoke refresh session in PostgreSQL
  void fetch(`${API_BASE_URL}/api/v1/auth/logout`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
  }).catch(() => {
    // Ignore network errors during session teardown
  });
}

export async function deleteAccount(): Promise<void> {
  try {
    await apiClient<{ detail: string }>('/api/v1/auth/me', {
      method: 'DELETE',
      requiresAuth: true,
    });
  } finally {
    clearStoredToken();
  }
}

export async function exportUserData(): Promise<any> {
  return apiClient<any>('/api/v1/auth/export', {
    method: 'GET',
    requiresAuth: true,
  });
}
