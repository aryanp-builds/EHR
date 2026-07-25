"use client";

import { useState } from "react";
import { Check, X, KeyRound, Clock, ShieldX } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  DataTable, EmptyState, BlockchainBadge, type Column,
} from "@/components/shared";
import { useAccessRequests, useAccessActions } from "@/features/access/api";
import { useAuth } from "@/features/auth/use-auth";
import type { AccessRequest } from "@/types/api";

const STATUS_VARIANT: Record<AccessRequest["status"], "warning" | "success" | "destructive" | "secondary"> = {
  pending: "warning", approved: "success", denied: "destructive", revoked: "secondary",
};

const TABS: { key: string; label: string }[] = [
  { key: "pending", label: "Pending" },
  { key: "approved", label: "Approved" },
  { key: "denied", label: "Denied" },
  { key: "", label: "All" },
];

export function AccessRequests() {
  const [tab, setTab] = useState("pending");
  const { user } = useAuth();
  // Consent is patient-only: only the record owner may grant/deny/revoke.
  // Doctors/nurses see this page as a read-only status view of their requests.
  const isPatient = user?.role === "patient";
  const { data, isLoading } = useAccessRequests({ status: tab || undefined, pageSize: 50 });
  const { grant, deny, revoke } = useAccessActions();
  const rows = data?.items ?? [];

  async function act(kind: "grant" | "deny" | "revoke", id: string) {
    try {
      if (kind === "grant") await grant.mutateAsync(id);
      if (kind === "deny") await deny.mutateAsync({ id });
      if (kind === "revoke") await revoke.mutateAsync(id);
      toast.success(`Request ${kind === "grant" ? "approved" : kind === "deny" ? "denied" : "revoked"} — recorded on-chain`);
    } catch {
      toast.error("Action failed");
    }
  }

  const columns: Column<AccessRequest>[] = [
    {
      key: "req", header: "Requester",
      cell: (r) => (
        <div>
          <p className="font-medium">{r.requesterName}</p>
          <p className="text-xs capitalize text-muted-foreground">{r.requesterRole}</p>
        </div>
      ),
    },
    { key: "rec", header: "Record", cell: (r) => <span className="text-sm">{r.recordTitle ?? r.recordId}</span> },
    { key: "when", header: "Requested", cell: (r) => <span className="text-sm text-muted-foreground">{new Date(r.requestedAt).toLocaleDateString()}</span> },
    { key: "status", header: "Status", cell: (r) => <Badge variant={STATUS_VARIANT[r.status]} className="capitalize">{r.status}</Badge> },
    { key: "tx", header: "On-chain", cell: (r) => <BlockchainBadge hash={r.txHash} />, align: "right" },
    {
      key: "actions", header: "", align: "right",
      cell: (r) => {
        if (!isPatient) {
          // non-owners (doctor/nurse) only see status — never a decision control
          return r.status === "pending"
            ? <span className="text-xs text-amber-500">Awaiting consent</span>
            : null;
        }
        return r.status === "pending" ? (
          <div className="flex justify-end gap-2">
            <Button size="sm" variant="outline" onClick={() => act("deny", r.id)} disabled={deny.isPending}><X className="h-3.5 w-3.5" /> Deny</Button>
            <Button size="sm" onClick={() => act("grant", r.id)} disabled={grant.isPending}><Check className="h-3.5 w-3.5" /> Grant</Button>
          </div>
        ) : r.status === "approved" ? (
          <Button size="sm" variant="ghost" className="text-destructive" onClick={() => act("revoke", r.id)} disabled={revoke.isPending}><ShieldX className="h-3.5 w-3.5" /> Revoke</Button>
        ) : null;
      },
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex gap-1 rounded-xl border bg-card p-1">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`flex-1 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${tab === t.key ? "bg-primary/10 text-primary" : "text-muted-foreground hover:bg-accent"}`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {!isLoading && rows.length === 0 ? (
        <EmptyState
          icon={tab === "pending" ? Clock : KeyRound}
          title={tab === "pending" ? "No pending requests" : "Nothing here"}
          description={tab === "pending" ? "Access requests awaiting your decision appear here." : undefined}
        />
      ) : (
        <DataTable columns={columns} rows={rows} rowKey={(r) => r.id} isLoading={isLoading} emptyTitle="No requests" />
      )}
    </div>
  );
}
