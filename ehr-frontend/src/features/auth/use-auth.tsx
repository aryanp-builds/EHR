"use client";

import { createContext, useContext, useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { authService } from "@/lib/api/services";
import { tokenStore } from "@/lib/auth/token";
import type { LoginPayload, RegisterPayload, User } from "@/types/api";

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (payload: LoginPayload) => Promise<User>;
  register: (payload: RegisterPayload) => Promise<User>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ["auth", "me"],
    queryFn: () => authService.me(),
    enabled: typeof window !== "undefined" && tokenStore.isAuthenticated(),
    staleTime: 5 * 60_000,
    retry: false,
  });

  // http.ts dispatches this when a token refresh fails.
  useEffect(() => {
    const handler = () => {
      queryClient.setQueryData(["auth", "me"], null);
      queryClient.clear();
      router.replace("/login");
    };
    window.addEventListener("auth:logout", handler);
    return () => window.removeEventListener("auth:logout", handler);
  }, [queryClient, router]);

  const value: AuthContextValue = {
    user: data ?? null,
    isLoading,
    isAuthenticated: Boolean(data),
    async login(payload) {
      const user = await authService.login(payload);
      queryClient.setQueryData(["auth", "me"], user);
      return user;
    },
    async register(payload) {
      const user = await authService.register(payload);
      queryClient.setQueryData(["auth", "me"], user);
      return user;
    },
    async logout() {
      await authService.logout();
      queryClient.setQueryData(["auth", "me"], null);
      queryClient.clear();
      router.replace("/login");
    },
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within <AuthProvider>");
  return ctx;
}
