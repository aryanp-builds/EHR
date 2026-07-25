"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard, FileText, UploadCloud, ShieldCheck, KeyRound,
  ScrollText, Boxes, UserCircle, Settings, type LucideIcon,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { navigation } from "@/config/site";
import type { Role } from "@/types/api";

const ICONS: Record<string, LucideIcon> = {
  LayoutDashboard, FileText, UploadCloud, ShieldCheck, KeyRound,
  ScrollText, Boxes, UserCircle, Settings,
};

export function SidebarNav({ role, onNavigate }: { role: Role; onNavigate?: () => void }) {
  const pathname = usePathname();
  const items = navigation.filter((n) => n.roles.includes(role));

  return (
    <nav className="flex flex-col gap-1 px-3">
      {items.map((item) => {
        const Icon = ICONS[item.icon] ?? LayoutDashboard;
        const active = pathname === item.href || pathname.startsWith(item.href + "/");
        return (
          <Link
            key={item.href}
            href={item.href}
            onClick={onNavigate}
            className={cn(
              "group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
              active
                ? "bg-primary/10 text-primary"
                : "text-muted-foreground hover:bg-accent hover:text-foreground",
            )}
          >
            <Icon className={cn("h-[18px] w-[18px]", active && "text-primary")} />
            <span>{item.title}</span>
            {active && <span className="ml-auto h-1.5 w-1.5 rounded-full bg-primary" />}
          </Link>
        );
      })}
    </nav>
  );
}
