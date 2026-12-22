"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { jwtDecode } from "jwt-decode";
import { User } from "@/types/index";
import { apiClient } from "@/lib/api";
import { getTokens, setTokens, clearTokens, setUser } from "@/lib/auth";
import { sanitizeUserForClient } from "@/lib/sanitizeUser";

interface AuthContextType {
  user: User | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (
    email: string,
    password: string,
    full_name: string,
    company_name?: string,
    options?: import("@/lib/api/authApi").RegisterOptions,
  ) => Promise<User>;
  registerPortal: (
    email: string,
    password: string,
    full_name: string,
  ) => Promise<User>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUserState] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isAuthenticated, setIsAuthenticated] = useState(false);

  useEffect(() => {
    let cancelled = false;

    const initAuth = async () => {
      const tokens = getTokens();
      if (!tokens?.access_token) {
        if (!cancelled) {
          setIsAuthenticated(false);
          setUserState(null);
          setIsLoading(false);
        }
        return;
      }

      try {
        if (tokens.refresh_token && tokens.access_token) {
          const decoded = jwtDecode<{ exp: number }>(tokens.access_token);
          const expMs = decoded.exp * 1000;
          if (Date.now() >= expMs) {
            await apiClient.refresh(tokens.refresh_token);
          }
        }
        const currentUser = sanitizeUserForClient(await apiClient.me());
        if (cancelled) return;
        setUser(currentUser);
        setUserState(currentUser);
        setIsAuthenticated(true);
      } catch {
        if (cancelled) return;
        clearTokens();
        setIsAuthenticated(false);
        setUserState(null);
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    };

    initAuth();
    return () => {
      cancelled = true;
    };
  }, []);

  const login = async (email: string, password: string): Promise<User> => {
    setIsLoading(true);
    try {
      await apiClient.login(email, password);
      const currentUser = sanitizeUserForClient(await apiClient.me());

      setUser(currentUser);
      setUserState(currentUser);
      setIsAuthenticated(true);
      return currentUser;
    } finally {
      setIsLoading(false);
    }
  };

  const register = async (
    email: string,
    password: string,
    full_name: string,
    company_name?: string,
    options?: import("@/lib/api/authApi").RegisterOptions,
  ): Promise<User> => {
    setIsLoading(true);
    try {
      await apiClient.register(
        email,
        password,
        full_name,
        company_name,
        options,
      );
      const currentUser = sanitizeUserForClient(await apiClient.me());

      setUser(currentUser);
      setUserState(currentUser);
      setIsAuthenticated(true);
      return currentUser;
    } finally {
      setIsLoading(false);
    }
  };

  const registerPortal = async (
    email: string,
    password: string,
    full_name: string,
  ): Promise<User> => {
    setIsLoading(true);
    try {
      await apiClient.registerPortal(email, password, full_name);
      const currentUser = sanitizeUserForClient(await apiClient.me());

      setUser(currentUser);
      setUserState(currentUser);
      setIsAuthenticated(true);
      return currentUser;
    } finally {
      setIsLoading(false);
    }
  };

  const logout = async () => {
    setIsLoading(true);
    try {
      const tokens = getTokens();
      if (tokens?.access_token) {
        try {
          await apiClient.logout();
        } catch {
          /* revoke best-effort; always clear locally */
        }
      }
      clearTokens();
      setUserState(null);
      setIsAuthenticated(false);
    } finally {
      setIsLoading(false);
    }
  };

  const refreshUser = async () => {
    try {
      const tokens = getTokens();
      if (tokens?.refresh_token && tokens.access_token) {
        const decoded = jwtDecode<{ exp: number }>(tokens.access_token);
        if (Date.now() >= decoded.exp * 1000) {
          await apiClient.refresh(tokens.refresh_token);
        }
      }
      const currentUser = sanitizeUserForClient(await apiClient.me());
      setUser(currentUser);
      setUserState(currentUser);
      setIsAuthenticated(true);
    } catch {
      clearTokens();
      setIsAuthenticated(false);
      setUserState(null);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        isAuthenticated,
        login,
        register,
        registerPortal,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return context;
}
