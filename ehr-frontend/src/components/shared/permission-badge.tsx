import { Check, X } from "lucide-react";
import { cn } from "@/lib/utils";

/** Allow/deny permission row used in policy previews and profile screens. */
export function PermissionBadge({ label, allowed }: { label: string; allowed: boolean }) {
  return (
    <div
      className={cn(
        "flex items-center gap-2.5 rounded-lg px-3 py-2.5 text-sm font-medium",
        allowed ? "bg-success/10 text-foreground" : "bg-destructive/8 text-muted-foreground",
      )}
    >
      <span
        className={cn(
          "grid h-5 w-5 place-items-center rounded-full text-white",
          allowed ? "bg-success" : "bg-destructive/80",
        )}
      >
        {allowed ? <Check className="h-3 w-3" /> : <X className="h-3 w-3" />}
      </span>
      {label}
    </div>
  );
}
