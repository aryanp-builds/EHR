"use client";

import { motion } from "framer-motion";
import { Check, X, Boxes, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { PERMISSION_KEYS, ROLE_DEFS } from "@/features/auth/constants";
import type { Role } from "@/types/api";

interface Props {
  role?: Role | "";
  name?: string;
  organization?: string;
  specialization?: string;
}

/** Live "Blockchain Attribute Preview" — mirrors what will be written on-chain. */
export function AttributePreview({ role, name, organization, specialization }: Props) {
  const def = ROLE_DEFS.find((r) => r.value === role);
  const ledger = {
    mspId: `${(organization || "Org").replace(/\s+/g, "")}MSP`,
    identity: { cn: name || "pending", role: role || null },
    attributes: {
      role: role || null,
      org: organization || null,
      spec: def?.professional ? specialization || null : null,
      "abac.init": "true",
    },
    enrollment: "pending",
  };

  return (
    <div className="rounded-2xl border bg-card p-6 shadow-soft">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Boxes className="h-4.5 w-4.5 text-primary" />
          <h3 className="text-sm font-semibold">Blockchain Attribute Preview</h3>
        </div>
        <Badge variant="default" className="gap-1">
          <Sparkles className="h-3 w-3" /> Active Policy
        </Badge>
      </div>
      <p className="mt-1 text-xs text-muted-foreground">
        On-chain policy attributes mapped in real time.
      </p>

      <div className="mt-4 rounded-xl border bg-accent/40 p-4">
        <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
          Identity Role
        </p>
        <p className={cn("mt-0.5 text-lg font-bold", role ? "text-primary" : "text-muted-foreground")}>
          {def?.label ?? "No role selected"}
        </p>
        <div className="mt-3 grid grid-cols-2 gap-3 text-sm">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
              Organization
            </p>
            <p className="truncate">{organization || "Not specified"}</p>
          </div>
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
              Identifier / Speciality
            </p>
            <p className="truncate">
              {def?.professional ? specialization || "Pending" : "Pending registration"}
            </p>
          </div>
        </div>
      </div>

      <p className="mt-5 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
        Generated Consensual Permissions
      </p>
      <div className="mt-2 space-y-2">
        {PERMISSION_KEYS.map((perm) => {
          const allowed = def?.permissions[perm] ?? false;
          return (
            <motion.div
              key={perm}
              layout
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
              {perm}
            </motion.div>
          );
        })}
      </div>

      <p className="mt-4 rounded-lg border bg-muted/40 px-3 py-2 text-xs text-muted-foreground">
        <span className="font-semibold text-foreground">Owner access:</span> the record owner always
        retains full access regardless of privacy level.
      </p>

      <p className="mt-4 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
        Ledger Metadata Mapping
      </p>
      <pre className="mt-1.5 overflow-auto rounded-xl bg-slate-950 p-3 text-[11px] leading-relaxed text-emerald-300">
        {JSON.stringify(ledger, null, 2)}
      </pre>
    </div>
  );
}
