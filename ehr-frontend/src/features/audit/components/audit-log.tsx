"use client";

import { useState } from "react";
import { Download, Filter, ChevronLeft, ChevronRight } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { DataTable, SearchBar, BlockchainBadge, type Column } from "@/components/shared";
import { useAudit, exportAudit } from "@/features/audit/api";
import type { AuditEvent } from "@/types/api";

const DECISIONS = ["", "ALLOW", "DENY", "INFO"] as const;
const PAGE_SIZE = 12;

export function AuditLog() {
  const [query, setQuery] = useState("");
  const [decision, setDecision] = useState("");
  const [page, setPage] = useState(1);

  const params = { query, decision: decision || undefined, page, pageSize: PAGE_SIZE };
  const { data, isLoading } = useAudit(params);
  const rows = data?.items ?? [];
  const total = data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  async function onExport() {
    try {
      await exportAudit({ query, decision: decision || undefined });
      toast.success("Audit log exported");
    } catch {
      toast.error("Export failed");
    }
  }

  const columns: Column<AuditEvent>[] = [
    {
      key: "action", header: "Event",
      cell: (e) => (
        <div>
          <p className="font-medium">{e.action.replace(/_/g, " ")}</p>
          {e.target && <p className="text-xs text-muted-foreground">{e.target}</p>}
        </div>
      ),
    },
    { key: "actor", header: "Actor", cell: (e) => (
      <div><p className="text-sm">{e.actorName ?? e.actorId}</p>
        {e.actorRole && <p className="text-xs capitalize text-muted-foreground">{e.actorRole}</p>}</div>
    ) },
    { key: "decision", header: "Decision", cell: (e) =>
      e.decision ? (
        <Badge variant={e.decision === "ALLOW" ? "success" : e.decision === "DENY" ? "destructive" : "secondary"}>{e.decision}</Badge>
      ) : <span className="text-muted-foreground">—</span> },
    { key: "tx", header: "On-chain", cell: (e) => <BlockchainBadge hash={e.txHash} /> },
    { key: "time", header: "Time", align: "right", cell: (e) => <span className="whitespace-nowrap text-sm text-muted-foreground">{new Date(e.timestamp).toLocaleString()}</span> },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <SearchBar placeholder="Search actions, actors, targets…" onSearch={(v) => { setQuery(v); setPage(1); }} className="max-w-sm flex-1" />
        <div className="flex items-center gap-1.5 rounded-lg border bg-card p-1">
          <Filter className="ml-1.5 h-3.5 w-3.5 text-muted-foreground" />
          {DECISIONS.map((d) => (
            <button
              key={d || "all"}
              onClick={() => { setDecision(d); setPage(1); }}
              className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${decision === d ? "bg-primary/10 text-primary" : "text-muted-foreground hover:bg-accent"}`}
            >
              {d || "All"}
            </button>
          ))}
        </div>
        <Button variant="outline" onClick={onExport} className="ml-auto"><Download className="h-4 w-4" /> Export CSV</Button>
      </div>

      <DataTable columns={columns} rows={rows} rowKey={(e) => e.id} isLoading={isLoading}
        emptyTitle="No audit events" emptyDescription="Actions across the platform will appear here." />

      {total > PAGE_SIZE && (
        <div className="flex items-center justify-between text-sm text-muted-foreground">
          <span>Page {page} of {pages} · {total.toLocaleString()} events</span>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}><ChevronLeft className="h-4 w-4" /> Prev</Button>
            <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => setPage((p) => p + 1)}>Next <ChevronRight className="h-4 w-4" /></Button>
          </div>
        </div>
      )}
    </div>
  );
}
