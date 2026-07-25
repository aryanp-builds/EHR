"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowLeft, FileText, ShieldCheck, UserRound, Stethoscope, Clock,
  Download, Boxes,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import {
  EncryptionBadge, IpfsBadge, TxBadge, VerifiedBadge, BlockchainBadge,
  Timeline, EmptyState, type TimelineItem,
} from "@/components/shared";
import { useRecord } from "@/features/records/api";
import { useAuth } from "@/features/auth/use-auth";
import { http } from "@/lib/api/http";
import { endpoints } from "@/lib/api/endpoints";
import { DiagnosisSection } from "./diagnosis-section";
import { RecordPreview } from "./record-preview";
import { accessService } from "@/lib/api/services/access.service";
import { blockchainService } from "@/lib/api/services/blockchain.service";
import { auditService } from "@/lib/api/services/audit.service";
import { qk } from "@/lib/api/query-keys";
import { formatBytes } from "@/lib/utils";

async function downloadContent(id: string, name: string) {
  const res = await http.get(endpoints.records.content(id), { responseType: "blob" });
  const url = URL.createObjectURL(res.data as Blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}

export function RecordDetails({ id }: { id: string }) {
  const { user } = useAuth();
  const { data: rec, isLoading } = useRecord(id);

  const grants = useQuery({
    queryKey: qk.access.grants(id),
    queryFn: () => accessService.grantsForRecord(id),
    enabled: Boolean(id),
  });
  const verify = useQuery({
    queryKey: qk.blockchain.verify(id),
    queryFn: () => blockchainService.verify(id),
    enabled: Boolean(id),
  });
  const history = useQuery({
    queryKey: qk.audit.list({ record: id }),
    queryFn: () => auditService.list({ query: id, pageSize: 20 }),
    enabled: Boolean(id),
  });

  if (isLoading) return <div className="h-64 animate-pulse rounded-2xl bg-muted/50" />;
  if (!rec) return <EmptyState icon={FileText} title="Record not found" />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Button asChild variant="ghost" size="icon"><Link href="/records"><ArrowLeft className="h-4 w-4" /></Link></Button>
          <div>
            <h1 className="text-2xl font-bold tracking-tight">{rec.title}</h1>
            <p className="text-sm text-muted-foreground">{rec.category ?? "General"} · {formatBytes(rec.sizeBytes)} · {new Date(rec.createdAt).toLocaleString()}</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <VerifiedBadge verified={verify.data?.verified} />
          <Button variant="outline" size="sm" onClick={() => downloadContent(rec.id, rec.title)}>
            <Download className="h-4 w-4" /> Download
          </Button>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* preview + patient */}
        <div className="space-y-6 lg:col-span-2">
          <Card className="overflow-hidden">
            <div className="flex items-center justify-between border-b px-5 py-3">
              <h3 className="text-sm font-semibold">Report preview</h3>
              <BlockchainBadge hash={rec.ipfsCid} label="cid" />
            </div>
            <RecordPreview id={rec.id} fileName={rec.title} />
          </Card>

          <Card className="p-5">
            <h3 className="mb-3 text-sm font-semibold">Patient details</h3>
            <dl className="grid grid-cols-2 gap-x-6 gap-y-3 text-sm">
              <Info label="Patient" value={rec.patientName ?? rec.patientId} icon={UserRound} />
              <Info label="Record ID" value={rec.id} />
              <Info label="File type" value={rec.fileType ?? "—"} />
              <Info label="Uploaded" value={new Date(rec.createdAt).toLocaleString()} />
            </dl>
          </Card>

          <DiagnosisSection recordId={id} canDiagnose={user?.role !== "patient"} />
        </div>

        {/* security + grants + timeline */}
        <div className="space-y-6">
          <Card className="p-5">
            <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold"><ShieldCheck className="h-4 w-4 text-primary" /> Security &amp; provenance</h3>
            <div className="space-y-3 text-sm">
              <div className="flex items-center justify-between"><span className="text-muted-foreground">Encryption</span><EncryptionBadge status={rec.encryptionStatus} /></div>
              <div className="flex items-center justify-between"><span className="text-muted-foreground">IPFS</span><IpfsBadge status={rec.ipfsStatus} /></div>
              <div className="flex items-center justify-between"><span className="text-muted-foreground">Ledger</span><TxBadge status={rec.txStatus} /></div>
              <Separator />
              <Field label="IPFS content ID"><BlockchainBadge hash={rec.ipfsCid} label="cid" /></Field>
              <Field label="Transaction hash"><BlockchainBadge hash={rec.txHash} label="tx" /></Field>
              {verify.data?.blockNumber != null && <Field label="Block"><span className="font-mono text-xs">#{verify.data.blockNumber}</span></Field>}
            </div>
          </Card>

          <Card className="p-5">
            <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold"><Stethoscope className="h-4 w-4 text-primary" /> Doctors with access</h3>
            {grants.data?.length ? (
              <ul className="space-y-2">
                {grants.data.map((g) => (
                  <li key={g.id} className="flex items-center justify-between rounded-lg border px-3 py-2 text-sm">
                    <span className="font-medium">{g.requesterName}</span>
                    <span className="text-xs text-muted-foreground">{g.decidedAt ? new Date(g.decidedAt).toLocaleDateString() : ""}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">No doctors have access yet.</p>
            )}
          </Card>

          <Card className="p-5">
            <h3 className="mb-4 flex items-center gap-2 text-sm font-semibold"><Clock className="h-4 w-4 text-primary" /> Access &amp; audit history</h3>
            {history.data?.items?.length ? (
              <Timeline items={history.data.items.slice(0, 8).map(toTimeline)} />
            ) : (
              <p className="text-sm text-muted-foreground">No history recorded.</p>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}

function Info({ label, value, icon: Icon }: { label: string; value?: string; icon?: typeof UserRound }) {
  return (
    <div>
      <dt className="flex items-center gap-1.5 text-xs text-muted-foreground">{Icon && <Icon className="h-3 w-3" />}{label}</dt>
      <dd className="mt-0.5 font-medium">{value ?? "—"}</dd>
    </div>
  );
}
function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <span className="text-muted-foreground">{label}</span>
      {children}
    </div>
  );
}
function toTimeline(e: { id: string; action: string; actorName?: string; timestamp: string; decision?: string; txHash?: string }): TimelineItem {
  const allow = e.decision === "ALLOW";
  const deny = e.decision === "DENY";
  return {
    id: e.id,
    title: e.action.replace(/_/g, " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase()),
    description: e.actorName ? `by ${e.actorName}` : undefined,
    timestamp: new Date(e.timestamp).toLocaleString(),
    icon: Boxes,
    tone: allow ? "success" : deny ? "destructive" : "default",
  };
}
