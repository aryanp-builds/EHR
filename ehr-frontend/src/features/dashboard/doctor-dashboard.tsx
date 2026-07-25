"use client";

import { useState } from "react";
import Link from "next/link";
import {
  Users, KeyRound, FileCheck2, ShieldCheck, Activity, ArrowRight, Check,
  UserRound, Clock, FileText, Eye,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { toast } from "sonner";
import {
  StatCard, AnalyticsCard, BarSeries, DataTable, SearchBar, Timeline,
  EmptyState, TxBadge, BlockchainBadge, type Column, type TimelineItem,
} from "@/components/shared";
import { useAuth } from "@/features/auth/use-auth";
import { useDashboardStats, useRecentAudit } from "@/features/dashboard/api";
import { useAccessRequests, useAccessActions } from "@/features/access/api";
import { useRecords } from "@/features/records/api";
import { useDirectory, type DirectoryPatient, type DirectoryRecord } from "@/features/directory/api";
import { initials } from "@/lib/utils";
import type { AccessRequest, AuditEvent, MedicalRecord } from "@/types/api";

export function DoctorDashboard() {
  const { user } = useAuth();
  const [query, setQuery] = useState("");
  const stats = useDashboardStats();
  const directory = useDirectory(query);
  const pending = useAccessRequests({ status: "pending", pageSize: 5 });
  const approved = useRecords({ pageSize: 5 });
  const audit = useRecentAudit(6);
  const { request } = useAccessActions();
  const s = stats.data;

  async function requestAccess(rec: DirectoryRecord) {
    try {
      await request.mutateAsync({ recordId: rec.id });
      toast.success("Access request sent — awaiting patient consent");
      directory.refetch();
    } catch { toast.error("Could not send request"); }
  }

  const recordCols: Column<MedicalRecord>[] = [
    { key: "t", header: "Record", cell: (r) => <div><p className="font-medium">{r.title}</p><p className="text-xs text-muted-foreground">{r.patientName ?? r.patientId}</p></div> },
    { key: "tx", header: "Ledger", cell: (r) => <TxBadge status={r.txStatus} /> },
    { key: "v", header: "Proof", cell: (r) => <BlockchainBadge hash={r.txHash} />, align: "right" },
    { key: "open", header: "", align: "right", cell: (r) => <Button asChild size="sm" variant="outline"><Link href={`/records/${r.id}`}><Eye className="h-3.5 w-3.5" /> View</Link></Button> },
  ];

  const patients = directory.data?.items ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 rounded-2xl border bg-gradient-to-br from-primary/10 via-card to-card p-6 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-sm text-muted-foreground">Clinician workspace</p>
          <h1 className="text-2xl font-bold tracking-tight">{user?.name}</h1>
          <p className="mt-1 text-sm text-muted-foreground">Search patients, request access, and review verified records.</p>
        </div>
        <div className="w-full sm:w-80">
          <SearchBar placeholder="Search patients by name…" onSearch={setQuery} />
        </div>
      </div>

      {/* patient directory — search results with request-access */}
      <Card className="p-5">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-lg font-semibold"><Users className="h-4 w-4 text-primary" /> Patient directory</h2>
          <span className="text-xs text-muted-foreground">{query ? `Results for “${query}”` : "All patients"}</span>
        </div>
        {directory.isLoading ? (
          <div className="h-24 animate-pulse rounded-xl bg-muted/50" />
        ) : patients.length === 0 ? (
          <EmptyState icon={UserRound} title={query ? "No patients match your search" : "No patients yet"}
            description="Try a different name, or ask patients to register and upload records." className="border-0 bg-transparent py-8" />
        ) : (
          <div className="space-y-3">
            {patients.map((p: DirectoryPatient) => (
              <div key={p.id} className="rounded-xl border p-4">
                <div className="flex items-center gap-3">
                  <Avatar><AvatarFallback>{initials(p.name)}</AvatarFallback></Avatar>
                  <div className="flex-1">
                    <p className="font-medium">{p.name}</p>
                    <p className="text-xs text-muted-foreground">{p.hospital || "—"} · {p.recordCount} record{p.recordCount === 1 ? "" : "s"}</p>
                  </div>
                </div>
                {p.records.length > 0 && (
                  <ul className="mt-3 space-y-2">
                    {p.records.map((r) => (
                      <li key={r.id} className="flex items-center gap-3 rounded-lg bg-muted/40 px-3 py-2">
                        <FileText className="h-4 w-4 text-muted-foreground" />
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-sm font-medium">{r.title}</p>
                          <p className="text-xs text-muted-foreground">{r.category} · {new Date(r.createdAt).toLocaleDateString()}</p>
                        </div>
                        {r.hasAccess ? (
                          <Button asChild size="sm" variant="outline"><Link href={`/records/${r.id}`}><Eye className="h-3.5 w-3.5" /> View</Link></Button>
                        ) : r.pending ? (
                          <Badge variant="warning"><Clock className="h-3 w-3" /> Requested</Badge>
                        ) : (
                          <Button size="sm" onClick={() => requestAccess(r)} disabled={request.isPending}><KeyRound className="h-3.5 w-3.5" /> Request access</Button>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Patients on network" value={s?.totalPatients ?? patients.length} icon={Users} accent="primary" />
        <StatCard label="Accessible records" value={s?.totalRecords ?? 0} icon={FileCheck2} accent="success" />
        <StatCard label="Pending requests" value={s?.pendingRequests ?? pending.data?.total ?? 0} icon={KeyRound} accent="warning" />
        <StatCard label="Verifications" value={s?.totalTransactions ?? 0} icon={ShieldCheck} accent="primary" />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <AnalyticsCard className="lg:col-span-2" title="Access activity" subtitle="Requests & verifications">
          {s?.series?.length ? <BarSeries data={s.series} /> :
            <EmptyState icon={Activity} title="No activity yet" className="border-0 bg-transparent py-10" />}
        </AnalyticsCard>

        <div>
          <h2 className="mb-3 text-lg font-semibold">My access requests</h2>
          <Card className="p-3">
            {pending.data?.items?.length ? (
              <ul className="space-y-2">
                {pending.data.items.map((r: AccessRequest) => (
                  <li key={r.id} className="rounded-lg border p-3">
                    <p className="text-sm font-medium">{r.recordTitle ?? "Record"}</p>
                    <p className="text-xs text-muted-foreground">Patient: {r.patientId}</p>
                    <p className="mt-2 text-xs font-medium text-amber-500">Awaiting patient consent…</p>
                  </li>
                ))}
              </ul>
            ) : <EmptyState icon={KeyRound} title="No pending requests" className="border-0 bg-transparent py-8" />}
          </Card>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-lg font-semibold">Accessible records</h2>
            <Button asChild variant="ghost" size="sm"><Link href="/records">View all <ArrowRight className="h-3.5 w-3.5" /></Link></Button>
          </div>
          <DataTable columns={recordCols} rows={approved.data?.items ?? []} rowKey={(r) => r.id}
            isLoading={approved.isLoading} emptyTitle="No records shared with you yet"
            emptyDescription="Request access to a patient's record above — it appears here once granted." />
        </div>
        <div>
          <h2 className="mb-3 text-lg font-semibold">Recent activity</h2>
          <Card className="p-5">
            {audit.data?.items?.length ? <Timeline items={audit.data.items.map(toTimeline)} /> :
              <EmptyState icon={Activity} title="No activity" className="border-0 bg-transparent py-8" />}
          </Card>
        </div>
      </div>
    </div>
  );
}

function toTimeline(e: AuditEvent): TimelineItem {
  const allow = e.decision === "ALLOW";
  return {
    id: e.id,
    title: e.action.replace(/_/g, " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase()),
    description: e.actorName ? `by ${e.actorName}` : undefined,
    timestamp: new Date(e.timestamp).toLocaleString(),
    icon: allow ? Check : Activity,
    tone: allow ? "success" : e.decision === "DENY" ? "destructive" : "default",
  };
}
