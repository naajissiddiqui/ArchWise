"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { archwiseApi } from "@/lib/api";
import {
  clearStoredSession,
  getStoredToken,
  getStoredUser,
  onAuthChange,
  setStoredSession,
} from "@/lib/auth";
import type { UserResponse } from "@/types/archwise";

interface AuthContextValue {
  user: UserResponse | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<UserResponse>;
  register: (email: string, fullName: string, password: string) => Promise<UserResponse>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    const token = getStoredToken();

    if (!token) {
      queueMicrotask(() => {
        if (!cancelled) {
          setUser(null);
          setLoading(false);
        }
      });
    } else {
      const cached = getStoredUser();
      if (cached) {
        queueMicrotask(() => {
          if (!cancelled) setUser(cached);
        });
      }
      archwiseApi
        .me()
        .then((me) => {
          if (cancelled) return;
          setStoredSession(token, me);
          setUser(me);
        })
        .catch(() => {
          if (cancelled) return;
          clearStoredSession();
          setUser(null);
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    }

    const unsubscribe = onAuthChange(() => {
      const currentToken = getStoredToken();
      setUser(currentToken ? getStoredUser() : null);
    });

    return () => {
      cancelled = true;
      unsubscribe();
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const res = await archwiseApi.login({ email, password });
    setStoredSession(res.access_token, res.user);
    setUser(res.user);
    return res.user;
  }, []);

  const register = useCallback(
    async (email: string, fullName: string, password: string) => {
      const res = await archwiseApi.register({
        email,
        full_name: fullName,
        password,
      });
      setStoredSession(res.access_token, res.user);
      setUser(res.user);
      return res.user;
    },
    []
  );

  const logout = useCallback(() => {
    clearStoredSession();
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
