"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { ApiError, apiFetch, getStoredToken, setStoredToken } from "@/lib/api";

const CACHED_USER_KEY = "kotoba_cached_user";

function getCachedUser(): AuthUser | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = localStorage.getItem(CACHED_USER_KEY);
    return raw ? (JSON.parse(raw) as AuthUser) : null;
  } catch {
    return null;
  }
}

function setCachedUser(user: AuthUser | null): void {
  if (typeof window === "undefined") return;
  try {
    if (user) {
      localStorage.setItem(CACHED_USER_KEY, JSON.stringify(user));
    } else {
      localStorage.removeItem(CACHED_USER_KEY);
    }
  } catch {
    // ignore storage quota errors
  }
}

export interface UserPreferences {
  show_furigana: boolean;
  show_romaji: boolean;
  explanation_language: string;
  daily_goal_minutes: number;
  target_jlpt_level: string;
  current_lesson_number: number;
  ai_tutor_level: "beginner" | "elementary" | "intermediate";
}

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: string;
  current_level: string;
  created_at: string;
  preferences: UserPreferences;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (fullName: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setCachedUser(null);
      setUser(null);
      setLoading(false);
      return;
    }

    // Restore cached user immediately so page reloads stay signed in without flicker
    const cached = getCachedUser();
    if (cached) {
      setUser(cached);
      setLoading(false);
    }

    const fetchMe = async (): Promise<AuthUser> => {
      try {
        return await apiFetch<AuthUser>("/auth/me");
      } catch (err) {
        // Retry once on transient network/5xx errors (e.g. serverless/DB cold start)
        if (!(err instanceof ApiError) || err.status >= 500) {
          await new Promise((r) => setTimeout(r, 1200));
          return await apiFetch<AuthUser>("/auth/me");
        }
        throw err;
      }
    };

    try {
      const me = await fetchMe();
      setCachedUser(me);
      setUser(me);
    } catch (err) {
      // Only log out when the server explicitly rejects the token (401/403)
      if (err instanceof ApiError && (err.status === 401 || err.status === 403)) {
        setStoredToken(null);
        setCachedUser(null);
        setUser(null);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const login = async (email: string, password: string) => {
    const res = await apiFetch<{ access_token: string; user: AuthUser }>("/auth/login", {
      method: "POST",
      auth: false,
      body: JSON.stringify({ email, password }),
    });
    setStoredToken(res.access_token);
    setCachedUser(res.user);
    setUser(res.user);
  };

  const register = async (fullName: string, email: string, password: string) => {
    const res = await apiFetch<{ access_token: string; user: AuthUser }>("/auth/register", {
      method: "POST",
      auth: false,
      body: JSON.stringify({ full_name: fullName, email, password }),
    });
    setStoredToken(res.access_token);
    setCachedUser(res.user);
    setUser(res.user);
  };

  const logout = async () => {
    try {
      await apiFetch("/auth/logout", { method: "POST" });
    } catch {
      // ignore network error on logout
    }
    setStoredToken(null);
    setCachedUser(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
