/**
 * Token storage. Kept in one place so the auth strategy (localStorage today,
 * httpOnly cookies later) can change without touching the rest of the app.
 */
import type { AuthTokens } from "@/types/api";

const ACCESS_KEY = "ml.accessToken";
const REFRESH_KEY = "ml.refreshToken";

const isBrowser = () => typeof window !== "undefined";

export const tokenStore = {
  getAccess(): string | null {
    return isBrowser() ? localStorage.getItem(ACCESS_KEY) : null;
  },
  getRefresh(): string | null {
    return isBrowser() ? localStorage.getItem(REFRESH_KEY) : null;
  },
  set(tokens: AuthTokens) {
    if (!isBrowser()) return;
    localStorage.setItem(ACCESS_KEY, tokens.accessToken);
    if (tokens.refreshToken) localStorage.setItem(REFRESH_KEY, tokens.refreshToken);
  },
  clear() {
    if (!isBrowser()) return;
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
  isAuthenticated(): boolean {
    return Boolean(this.getAccess());
  },
};
