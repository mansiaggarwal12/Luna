import { describe, it, expect, beforeEach, vi } from 'vitest';
import {
  apiClient,
  getStoredToken,
  setStoredToken,
  clearStoredToken,
  ApiClientError,
} from '../api/client';

describe('API Client', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it('attaches Authorization header when token exists', async () => {
    setStoredToken('mock-jwt-token-xyz');

    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ id: 'user-1', email: 'test@example.com' }),
    });
    vi.stubGlobal('fetch', mockFetch);

    await apiClient('/api/v1/auth/me', { requiresAuth: true });

    expect(mockFetch).toHaveBeenCalledTimes(1);
    const [, callInit] = mockFetch.mock.calls[0];
    expect(callInit.headers['Authorization']).toBe('Bearer mock-jwt-token-xyz');
  });

  it('does not attach Authorization header when no token exists', async () => {
    clearStoredToken();

    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({}),
    });
    vi.stubGlobal('fetch', mockFetch);

    await apiClient('/api/v1/auth/login', { requiresAuth: false });

    expect(mockFetch).toHaveBeenCalledTimes(1);
    const [, callInit] = mockFetch.mock.calls[0];
    expect(callInit.headers['Authorization']).toBeUndefined();
  });

  it('clears token when receiving 401 unauthorized', async () => {
    setStoredToken('expired-or-invalid-token');
    expect(getStoredToken()).toBe('expired-or-invalid-token');

    const mockFetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      statusText: 'Unauthorized',
      json: async () => ({ detail: 'Invalid authentication credentials' }),
    });
    vi.stubGlobal('fetch', mockFetch);

    await expect(apiClient('/api/v1/auth/me')).rejects.toThrow(ApiClientError);
    expect(getStoredToken()).toBeNull();
  });

  it('correctly handles network/connection failure', async () => {
    const mockFetch = vi.fn().mockRejectedValue(new Error('Connection refused'));
    vi.stubGlobal('fetch', mockFetch);

    await expect(apiClient('/api/v1/health')).rejects.toThrow(
      'Unable to connect to LUNA server: Connection refused'
    );
  });
});
