import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

export interface TimelineItem {
  id: string;
  title: string;
  description?: string;
  timestamp?: string;
  icon: LucideIcon;
  tone?: "default" | "success" | "warning" | "destructive";
  meta?: React.ReactNode;
}

const TONES = {
  default: "bg-primary/10 text-primary",
  success: "bg-success/12 text-success",
  warning: "bg-warning/15 text-warning",
  destructive: "bg-destructive/12 text-destructive",
} as const;

export function Timeline({ items }: { items: TimelineItem[] }) {
  return (
    <ol className="relative space-y-6">
      {items.map((item, i) => {
        const Icon = item.icon;
        const last = i === items.length - 1;
        return (
          <li key={item.id} className="relative flex gap-4">
            {!last && <span className="absolute left-[18px] top-10 h-[calc(100%-8px)] w-px bg-border" />}
            <span
              className={cn(
                "z-10 grid h-9 w-9 shrink-0 place-items-center rounded-full ring-4 ring-background",
                TONES[item.tone ?? "default"],
              )}
            >
              <Icon className="h-4 w-4" />
            </span>
            <div className="flex-1 pb-1">
              <div className="flex flex-wrap items-center justify-between gap-x-3">
                <p className="text-sm font-semibold">{item.title}</p>
                {item.timestamp && (
                  <time className="text-xs text-muted-foreground">{item.timestamp}</time>
                )}
              </div>
              {item.description && (
                <p className="mt-0.5 text-sm text-muted-foreground">{item.description}</p>
              )}
              {item.meta && <div className="mt-2">{item.meta}</div>}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
