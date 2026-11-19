/**
 * LUNA Authentication Context
 * Manages user identity, session bootstrap, login, registration, and logout flows.
 */

import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  getCurrentUser,
  login as apiLogin,
  register as apiRegister,
  logout as apiLogout,
} from '../api/auth';
import {
  getStoredToken,
  clearStoredToken,
  setOnUnauthorizedCallback,
} from '../api/client';
import type { LoginRequest, RegisterRequest, User } from '../types/auth';

export interface AuthContextType {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (data: LoginRequest) => Promise<void>;
  register: (data: RegisterRequest) => Promise<User>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AUTH_USER_QUERY_KEY = ['currentUser'];

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const queryClient = useQueryClient();
  const [token, setToken] = useState<string | null>(() => getStoredToken());
  const [isInitializing, setIsInitializing] = useState<boolean>(true);

  // TanStack Query handles the server state for /auth/me
  const {
    data: user,
    isLoading: isQueryLoading,
    isError,
  } = useQuery<User>({
    queryKey: AUTH_USER_QUERY_KEY,
    queryFn: getCurrentUser,
    enabled: !!token,
    retry: false,
    staleTime: 5 * 60 * 1000,
  });

  const logout = useCallback(() => {
    void apiLogout();
    setToken(null);
    queryClient.setQueryData(AUTH_USER_QUERY_KEY, null);
    queryClient.removeQueries({ queryKey: AUTH_USER_QUERY_KEY });
  }, [queryClient]);

  // Handle unauthorized responses anywhere in the application
  useEffect(() => {
    setOnUnauthorizedCallback(() => {
      logout();
    });
    return () => {
      setOnUnauthorizedCallback(null);
    };
  }, [logout]);

  // Handle invalid/expired token detected by query failure
  useEffect(() => {
    if (token && isError) {
      clearStoredToken();
      setToken(null);
      queryClient.setQueryData(AUTH_USER_QUERY_KEY, null);
    }
  }, [token, isError, queryClient]);

  // Bootstrap resolution
  useEffect(() => {
    if (!token) {
      setIsInitializing(false);
    } else if (!isQueryLoading) {
      setIsInitializing(false);
    }
  }, [token, isQueryLoading]);

  const login = async (data: LoginRequest): Promise<void> => {
    const res = await apiLogin(data);
    setToken(res.access_token);
    // Invalidate and immediately fetch the fresh user profile
    await queryClient.invalidateQueries({ queryKey: AUTH_USER_QUERY_KEY });
  };

  const register = async (data: RegisterRequest): Promise<User> => {
    return apiRegister(data);
  };

  const value: AuthContextType = {
    user: user ?? null,
    isAuthenticated: !!token && !!user,
    isLoading: isInitializing || (!!token && isQueryLoading),
    login,
    register,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = (): AuthContextType => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};
