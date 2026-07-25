"use client";

import {
  Users, Stethoscope, Building2, Boxes, Activity, ShieldCheck, Server, ScrollText,
} from "lucide-react";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import {
  StatCard, AnalyticsCard, AreaTrend, Timeline, EmptyState, BlockchainBadge,
  type TimelineItem,
} from "@/components/shared";
import { useAuth } from "@/features/auth/use-auth";
import { useDashboardStats, useRecentAudit, useBlockchainHealth } from "@/features/dashboard/api";
import type { AuditEvent } from "@/types/api";

export function AdminDashboard() {
  const { user } = useAuth();
  const stats = useDashboardStats();
  const health = useBlockchainHealth();
  const audit = useRecentAudit(8);
  const s = stats.data;
  const h = health.data;

  const systems = [
    { label: "Blockchain network", ok: h?.status === "healthy", detail: h?.status ?? "checking…" },
    { label: "IPFS storage", ok: true, detail: "operational" },
    { label: "Encryption service", ok: true, detail: "operational" },
    { label: "API gateway", ok: true, detail: "operational" },
  ];

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border bg-gradient-to-br from-primary/10 via-card to-card p-6">
        <p className="text-sm text-muted-foreground">Administrator console</p>
        <h1 className="text-2xl font-bold tracking-tight">{user?.name}</h1>
        <p className="mt-1 text-sm text-muted-foreground">Network-wide health, usage, and audit oversight.</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Patients" value={s?.totalPatients ?? 0} icon={Users} accent="primary" />
        <StatCard label="Doctors" value={s?.totalDoctors ?? 0} icon={Stethoscope} accent="success" />
        <StatCard label="Hospitals" value={s?.totalHospitals ?? 0} icon={Building2} accent="primary" />
        <StatCard label="Transactions" value={s?.totalTransactions ?? 0} icon={Boxes} accent="warning" />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <AnalyticsCard className="lg:col-span-2" title="Network activity" subtitle="Transactions & access decisions">
          {s?.series?.length ? <AreaTrend data={s.series} /> :
            <EmptyState icon={Activity} title="No data yet" className="border-0 bg-transparent py-10" />}
        </AnalyticsCard>

        <Card className="p-5">
          <h3 className="mb-4 flex items-center gap-2 text-sm font-semibold"><Server className="h-4 w-4 text-primary" /> System status</h3>
          <ul className="space-y-3">
            {systems.map((sys) => (
              <li key={sys.label} className="flex items-center justify-between">
                <span className="text-sm">{sys.label}</span>
                <Badge variant={sys.ok ? "success" : "destructive"} className="capitalize">{sys.detail}</Badge>
              </li>
            ))}
          </ul>
          <div className="mt-4 rounded-lg border bg-muted/30 p-3 text-xs text-muted-foreground">
            <div className="flex items-center justify-between"><span>Block height</span><span className="font-mono">{h?.blockHeight?.toLocaleString() ?? "—"}</span></div>
            <div className="mt-1 flex items-center justify-between"><span>Peers</span><span className="font-mono">{h?.peers ?? "—"}</span></div>
          </div>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-5 lg:col-span-1">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold"><ShieldCheck className="h-4 w-4 text-primary" /> Audit statistics</h3>
          <div className="space-y-3">
            <Stat label="Total events" value={audit.data?.total ?? 0} />
            <Stat label="Records stored" value={s?.totalRecords ?? 0} />
            <Stat label="Pending requests" value={s?.pendingRequests ?? 0} />
          </div>
        </Card>

        <div className="lg:col-span-2">
          <h2 className="mb-3 flex items-center gap-2 text-lg font-semibold"><ScrollText className="h-4 w-4 text-muted-foreground" /> Recent events</h2>
          <Card className="p-5">
            {audit.data?.items?.length ? <Timeline items={audit.data.items.map(toTimeline)} /> :
              <EmptyState icon={Activity} title="No events" className="border-0 bg-transparent py-8" />}
          </Card>
        </div>
      </div>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="flex items-center justify-between rounded-lg border bg-muted/30 px-3 py-2.5">
      <span className="text-sm text-muted-foreground">{label}</span>
      <span className="text-lg font-bold tabular-nums">{value.toLocaleString()}</span>
    </div>
  );
}
function toTimeline(e: AuditEvent): TimelineItem {
  return {
    id: e.id,
    title: e.action.replace(/_/g, " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase()),
    description: [e.actorName, e.target].filter(Boolean).join(" · ") || undefined,
    timestamp: new Date(e.timestamp).toLocaleString(),
    icon: Boxes,
    tone: e.decision === "ALLOW" ? "success" : e.decision === "DENY" ? "destructive" : "default",
    meta: e.txHash ? <BlockchainBadge hash={e.txHash} /> : undefined,
  };
}
