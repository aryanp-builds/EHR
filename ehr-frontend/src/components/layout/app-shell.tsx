"use client";

import { useState } from "react";
import Link from "next/link";
import { ShieldCheck, X } from "lucide-react";
import { cn } from "@/lib/utils";
import { siteConfig } from "@/config/site";
import { useAuth } from "@/features/auth/use-auth";
import { SidebarNav } from "./sidebar-nav";
import { AppHeader } from "./app-header";

function Brand() {
  return (
    <Link href="/dashboard" className="flex items-center gap-2.5 px-5 py-5">
      <span className="grid h-9 w-9 place-items-center rounded-xl bg-primary text-primary-foreground shadow-glow">
        <ShieldCheck className="h-5 w-5" />
      </span>
      <div className="leading-tight">
        <p className="text-[15px] font-bold">{siteConfig.name}</p>
        <p className="text-[9px] font-semibold uppercase tracking-[0.16em] text-muted-foreground">
          {siteConfig.tagline}
        </p>
      </div>
    </Link>
  );
}

function ConsensusPill() {
  return (
    <div className="mx-3 mb-3 mt-auto rounded-xl border bg-card p-3">
      <div className="flex items-center gap-2 text-xs font-medium">
        <span className="relative flex h-2 w-2">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-success opacity-60" />
          <span className="relative inline-flex h-2 w-2 rounded-full bg-success" />
        </span>
        Ledger consensus active
      </div>
      <p className="mt-1 text-[11px] text-muted-foreground">Permissioned network · healthy</p>
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  if (!user) return null;

  return (
    <div className="min-h-screen bg-muted/30">
      {/* desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 flex-col border-r bg-card lg:flex">
        <Brand />
        <div className="flex-1 overflow-y-auto py-2 scrollbar-thin">
          <SidebarNav role={user.role} />
        </div>
        <ConsensusPill />
      </aside>

      {/* mobile drawer */}
      <div className={cn("fixed inset-0 z-50 lg:hidden", mobileOpen ? "" : "pointer-events-none")}>
        <div
          className={cn("absolute inset-0 bg-foreground/40 transition-opacity", mobileOpen ? "opacity-100" : "opacity-0")}
          onClick={() => setMobileOpen(false)}
        />
        <aside
          className={cn(
            "absolute inset-y-0 left-0 flex w-72 flex-col border-r bg-card transition-transform",
            mobileOpen ? "translate-x-0" : "-translate-x-full",
          )}
        >
          <div className="flex items-center justify-between pr-3">
            <Brand />
            <button onClick={() => setMobileOpen(false)} className="rounded-lg p-2 hover:bg-accent">
              <X className="h-5 w-5" />
            </button>
          </div>
          <div className="flex-1 overflow-y-auto py-2">
            <SidebarNav role={user.role} onNavigate={() => setMobileOpen(false)} />
          </div>
          <ConsensusPill />
        </aside>
      </div>

      {/* main column */}
      <div className="lg:pl-64">
        <AppHeader onMenu={() => setMobileOpen(true)} />
        <main className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6 lg:px-8">{children}</main>
      </div>
    </div>
  );
}
