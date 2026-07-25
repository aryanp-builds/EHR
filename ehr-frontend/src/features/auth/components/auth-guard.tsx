"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import { useAuth } from "@/features/auth/use-auth";
import { tokenStore } from "@/lib/auth/token";

/** Guards protected routes: redirects unauthenticated users to /login. */
export function AuthGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const { isLoading, isAuthenticated } = useAuth();
  const hasToken = typeof window !== "undefined" && tokenStore.isAuthenticated();

  useEffect(() => {
    if (!hasToken) router.replace("/login");
    else if (!isLoading && !isAuthenticated) router.replace("/login");
  }, [hasToken, isLoading, isAuthenticated, router]);

  if (!hasToken || isLoading || !isAuthenticated) {
    return (
      <div className="grid min-h-screen place-items-center">
        <Loader2 className="h-6 w-6 animate-spin text-primary" />
      </div>
    );
  }
  return <>{children}</>;
}
