/**
 * LUNA Centralized API Client
 *
 * Handles base URL configuration, bearer token injection, JSON serialization,
 * request timeouts, HttpOnly cookie credentials, silent token refresh,
 * and structured HTTP error responses.
 */

import type { ApiErrorResponse } from '../types/auth';

const TOKEN_STORAGE_KEY = 'luna_access_token';
const DEFAULT_TIMEOUT_MS = 15000;

export class ApiClientError extends Error {
  status: number;
  data: ApiErrorResponse | null;

  constructor(status: number, message: string, data: ApiErrorResponse | null = null) {
    super(message);
    this.name = 'ApiClientError';
    this.status = status;
    this.data = data;
  }
}

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string): void {
  try {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } catch {
    // Handle quota or private browsing errors gracefully
  }
}

export function clearStoredToken(): void {
  try {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // Ignore storage clear errors
  }
}

// Callback for 401 unauthorized handling
let onUnauthorizedCallback: (() => void) | null = null;

export function setOnUnauthorizedCallback(callback: (() => void) | null): void {
  onUnauthorizedCallback = callback;
}

// Environment-based API Base URL
// In production builds without VITE_API_BASE_URL, use same-origin ("") for single-URL deployments.
const configuredApiBaseUrl = (import.meta.env.VITE_API_BASE_URL as string | undefined)
  ?.trim()
  .replace(/\/+$/, '');

export const API_BASE_URL: string =
  configuredApiBaseUrl !== undefined && configuredApiBaseUrl !== ''
    ? configuredApiBaseUrl
    : import.meta.env.DEV
      ? 'http://127.0.0.1:8000'
      : '';

interface RequestOptions extends RequestInit {
  requiresAuth?: boolean;
  timeoutMs?: number;
  _retry?: boolean;
}

// In-flight refresh promise to deduplicate concurrent 401 refresh calls
let refreshPromise: Promise<string | null> | null = null;

async function attemptSilentRefresh(): Promise<string | null> {
  if (refreshPromise) {
    return refreshPromise;
  }

  refreshPromise = (async () => {
    try {
      const url = `${API_BASE_URL}/api/v1/auth/refresh`;
      const res = await fetch(url, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
      });

      if (!res.ok) {
        clearStoredToken();
        return null;
      }

      const data = (await res.json()) as { access_token?: string };
      if (data && data.access_token) {
        setStoredToken(data.access_token);
        return data.access_token;
      }
      clearStoredToken();
      return null;
    } catch {
      clearStoredToken();
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

export async function apiClient<T>(
  endpoint: string,
  options: RequestOptions = {}
): Promise<T> {
  const {
    requiresAuth = true,
    headers = {},
    timeoutMs = DEFAULT_TIMEOUT_MS,
    signal,
    _retry = false,
    ...restOptions
  } = options;

  const url = `${API_BASE_URL}${endpoint.startsWith('/') ? endpoint : `/${endpoint}`}`;

  const requestHeaders: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(headers as Record<string, string>),
  };

  if (requiresAuth) {
    const token = getStoredToken();
    if (token) {
      requestHeaders['Authorization'] = `Bearer ${token}`;
    }
  }

  // Setup abort controller for client-side timeout
  const controller = new AbortController();
  let timedOut = false;

  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  if (signal) {
    signal.addEventListener('abort', () => controller.abort());
  }

  let response: Response;
  try {
    response = await fetch(url, {
      ...restOptions,
      credentials: 'include', // Include HttpOnly cookies across same/cross-origin requests
      headers: requestHeaders,
      signal: controller.signal,
    });
  } catch (err: unknown) {
    clearTimeout(timer);
    if (timedOut) {
      throw new ApiClientError(0, `Request timed out after ${timeoutMs}ms. Please verify connection and retry.`);
    }
    const message = err instanceof Error ? err.message : 'Network error';
    throw new ApiClientError(0, `Unable to connect to LUNA server: ${message}`);
  } finally {
    clearTimeout(timer);
  }

  if (!response.ok) {
    // Intercept 401 for authenticated application routes and attempt silent refresh once
    const isAuthRoute =
      endpoint.includes('/auth/login') ||
      endpoint.includes('/auth/register') ||
      endpoint.includes('/auth/refresh') ||
      endpoint.includes('/auth/logout');

    if (response.status === 401 && !_retry && !isAuthRoute) {
      const newToken = await attemptSilentRefresh();
      if (newToken) {
        return apiClient<T>(endpoint, {
          ...options,
          _retry: true,
        });
      }
    }

    let errorData: ApiErrorResponse | null = null;
    let errorMessage = `Request failed with status ${response.status}`;

    try {
      errorData = await response.json();
      if (errorData && typeof errorData.detail === 'string') {
        errorMessage = errorData.detail;
      } else if (errorData && Array.isArray(errorData.detail)) {
        errorMessage = errorData.detail.map((d) => d.msg).join(', ');
      }
    } catch {
      errorMessage = response.statusText || errorMessage;
    }

    if (response.status === 401 && !isAuthRoute) {
      clearStoredToken();
      if (onUnauthorizedCallback) {
        onUnauthorizedCallback();
      }
    }

    throw new ApiClientError(response.status, errorMessage, errorData);
  }

  if (response.status === 204) {
    return {} as T;
  }

  return (await response.json()) as T;
}
