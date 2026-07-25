import { api } from "@/lib/api/http";
import { endpoints } from "@/lib/api/endpoints";
import { tokenStore } from "@/lib/auth/token";
import type { AuthTokens, LoginPayload, RegisterPayload, User } from "@/types/api";

interface AuthResponse extends AuthTokens {
  user: User;
}

export const authService = {
  async login(payload: LoginPayload): Promise<User> {
    const data = await api.post<AuthResponse>(endpoints.auth.login, payload);
    tokenStore.set(data);
    return data.user;
  },

  async register(payload: RegisterPayload): Promise<User> {
    const data = await api.post<AuthResponse>(endpoints.auth.register, payload);
    tokenStore.set(data);
    return data.user;
  },

  async me(): Promise<User> {
    return api.get<User>(endpoints.auth.me);
  },

  async logout(): Promise<void> {
    try {
      await api.post(endpoints.auth.logout);
    } finally {
      tokenStore.clear();
    }
  },
};
