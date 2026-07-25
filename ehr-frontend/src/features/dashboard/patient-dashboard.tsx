"use client";

import Link from "next/link";
import {
  FileText, KeyRound, HardDrive, Boxes, UploadCloud, ShieldCheck, Activity,
  ArrowRight, FileUp, CircleCheck, CircleX,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import {
  StatCard, AnalyticsCard, AreaTrend, DataTable, Timeline, EmptyState,
  EncryptionBadge, TxBadge, BlockchainBadge, type Column, type TimelineItem,
} from "@/components/shared";
import { useAuth } from "@/features/auth/use-auth";
import { useRecords } from "@/features/records/api";
import { useAccessRequests } from "@/features/access/api";
import {
  useDashboardStats, useBlockchainHealth, useRecentAudit,
} from "@/features/dashboard/api";
import { formatBytes } from "@/lib/utils";
import type { MedicalRecord, AccessRequest, AuditEvent } from "@/types/api";

export function PatientDashboard() {
  const { user } = useAuth();
  const stats = useDashboardStats();
  const records = useRecords({ pageSize: 5 });
  const requests = useAccessRequests({ status: "pending", pageSize: 5 });
  const health = useBlockchainHealth();
  const audit = useRecentAudit(6);

  const s = stats.data;
  const usedPct = s?.storageUsedBytes && s?.storageQuotaBytes
    ? Math.min(100, Math.round((s.storageUsedBytes / s.storageQuotaBytes) * 100))
    : 0;

  const recordCols: Column<MedicalRecord>[] = [
    { key: "title", header: "Record", cell: (r) => (
      <div><p className="font-medium">{r.title}</p>
        <p className="text-xs text-muted-foreground">{r.category ?? "General"} · {formatBytes(r.sizeBytes)}</p></div>
    ) },
    { key: "enc", header: "Encryption", cell: (r) => <EncryptionBadge status={r.encryptionStatus} /> },
    { key: "tx", header: "Ledger", cell: (r) => <TxBadge status={r.txStatus} /> },
    { key: "cid", header: "IPFS", cell: (r) => <BlockchainBadge hash={r.ipfsCid} label="cid" />, align: "right" },
  ];

  return (
    <div className="space-y-6">
      {/* welcome */}
      <div className="flex flex-col gap-4 rounded-2xl border bg-gradient-to-br from-primary/10 via-card to-card p-6 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-sm text-muted-foreground">Welcome back</p>
          <h1 className="text-2xl font-bold tracking-tight">{user?.name}</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Your records are encrypted and anchored on the ledger. You control every access grant.
          </p>
        </div>
        <div className="flex gap-2">
          <Button asChild><Link href="/records/upload"><UploadCloud className="h-4 w-4" /> Upload record</Link></Button>
          <Button asChild variant="outline"><Link href="/access/grants"><ShieldCheck className="h-4 w-4" /> Manage access</Link></Button>
        </div>
      </div>

      {/* stats */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Medical records" value={s?.totalRecords ?? 0} icon={FileText} accent="primary" />
        <StatCard label="Pending requests" value={s?.pendingRequests ?? requests.data?.total ?? 0} icon={KeyRound} accent="warning" />
        <StatCard label="Blockchain transactions" value={s?.totalTransactions ?? 0} icon={Boxes} accent="success" />
        <StatCard label="Storage used" value={formatBytes(s?.storageUsedBytes)} icon={HardDrive} accent="primary"
          hint={s?.storageQuotaBytes ? `of ${formatBytes(s.storageQuotaBytes)}` : undefined} />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* chart */}
        <AnalyticsCard className="lg:col-span-2" title="Record activity" subtitle="Uploads & access over time">
          {s?.series?.length ? (
            <AreaTrend data={s.series} />
          ) : (
            <EmptyState icon={Activity} title="No activity yet" description="Upload your first record to see trends." className="border-0 bg-transparent py-10" />
          )}
        </AnalyticsCard>

        {/* blockchain + storage */}
        <div className="space-y-6">
          <Card className="p-5">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">Blockchain status</h3>
              <span className={`inline-flex items-center gap-1.5 text-xs font-medium ${health.data?.status === "healthy" ? "text-success" : "text-warning"}`}>
                <span className="relative flex h-2 w-2">
                  <span className="absolute h-full w-full animate-ping rounded-full bg-current opacity-50" />
                  <span className="relative h-2 w-2 rounded-full bg-current" />
                </span>
                {health.data?.status ?? "checking…"}
              </span>
            </div>
            <dl className="mt-4 space-y-2.5 text-sm">
              <Row label="Block height" value={health.data?.blockHeight?.toLocaleString() ?? "—"} />
              <Row label="Peers" value={health.data?.peers ?? "—"} />
              <Row label="Consensus" value={health.data?.consensus ?? "—"} />
            </dl>
          </Card>
          <Card className="p-5">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="text-sm font-semibold">Storage usage</h3>
              <HardDrive className="h-4 w-4 text-muted-foreground" />
            </div>
            <Progress value={usedPct} />
            <p className="mt-2 text-xs text-muted-foreground">
              {formatBytes(s?.storageUsedBytes)} used{s?.storageQuotaBytes ? ` of ${formatBytes(s.storageQuotaBytes)} (${usedPct}%)` : ""}
            </p>
          </Card>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* recent records */}
        <div className="lg:col-span-2">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-lg font-semibold">Recent records</h2>
            <Button asChild variant="ghost" size="sm"><Link href="/records">View all <ArrowRight className="h-3.5 w-3.5" /></Link></Button>
          </div>
          <DataTable
            columns={recordCols}
            rows={records.data?.items ?? []}
            rowKey={(r) => r.id}
            isLoading={records.isLoading}
            emptyTitle="No records yet"
            emptyDescription="Upload a medical record to store it securely on-chain."
          />
        </div>

        {/* activity timeline */}
        <div>
          <h2 className="mb-3 text-lg font-semibold">Recent activity</h2>
          <Card className="p-5">
            {audit.data?.items?.length ? (
              <Timeline items={audit.data.items.map(auditToTimeline)} />
            ) : (
              <EmptyState icon={Activity} title="No activity" className="border-0 bg-transparent py-8" />
            )}
          </Card>
        </div>
      </div>

      {/* pending access requests */}
      {(requests.data?.items?.length ?? 0) > 0 && (
        <div>
          <h2 className="mb-3 text-lg font-semibold">Pending access requests</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            {requests.data!.items.map((req: AccessRequest) => (
              <Card key={req.id} className="flex items-center justify-between p-4">
                <div>
                  <p className="text-sm font-medium">{req.requesterName}</p>
                  <p className="text-xs text-muted-foreground">wants access to {req.recordTitle ?? "a record"}</p>
                </div>
                <Button asChild size="sm" variant="outline"><Link href="/access/requests">Review</Link></Button>
              </Card>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="font-medium tabular-nums">{value}</dd>
    </div>
  );
}

function auditToTimeline(e: AuditEvent): TimelineItem {
  const allow = e.decision === "ALLOW";
  const deny = e.decision === "DENY";
  return {
    id: e.id,
    title: e.action.replace(/_/g, " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase()),
    description: e.actorName ? `by ${e.actorName}` : undefined,
    timestamp: e.timestamp ? new Date(e.timestamp).toLocaleString() : undefined,
    icon: allow ? CircleCheck : deny ? CircleX : e.action.includes("UPLOAD") ? FileUp : Activity,
    tone: allow ? "success" : deny ? "destructive" : "default",
    meta: e.txHash ? <BlockchainBadge hash={e.txHash} /> : undefined,
  };
}
