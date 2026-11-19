/**
 * LUNA Authentication TypeScript Definitions
 * Aligned with FastAPI backend schemas (backend/app/schemas/auth.py).
 */

export interface User {
  id: string;
  email: string | null;
  created_at: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface ValidationErrorDetail {
  loc: (string | number)[];
  msg: string;
  type: string;
}

export interface ApiErrorResponse {
  detail?: string | ValidationErrorDetail[];
  message?: string;
}
