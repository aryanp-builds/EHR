"use client";

import { useState } from "react";
import { Stethoscope, Sparkles, Plus, Loader2, FileText, Boxes } from "lucide-react";
import { toast } from "sonner";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Modal } from "@/components/shared/modal";
import { BlockchainBadge } from "@/components/shared";
import { useDiagnoses, useDiagnosisActions } from "@/features/records/api";
import type { ApiError } from "@/lib/api/http";

export function DiagnosisSection({ recordId, canDiagnose }: { recordId: string; canDiagnose: boolean }) {
  const { data, isLoading } = useDiagnoses(recordId);
  const { analyze, add } = useDiagnosisActions(recordId);
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [report, setReport] = useState("");
  const [ai, setAi] = useState("");

  const items = data?.items ?? [];

  async function runAI() {
    try {
      const { summary } = await analyze.mutateAsync();
      setAi(summary);
      if (!report) setReport(summary + "\n\nAssessment: ");
    } catch (e) {
      toast.error((e as ApiError).message ?? "Analysis failed");
    }
  }

  async function submit() {
    if (!report.trim()) return;
    try {
      await add.mutateAsync({ title: title || undefined, report, aiSummary: ai || undefined });
      toast.success("Diagnosis report published — encrypted for the patient & anchored on-chain");
      setOpen(false); setTitle(""); setReport(""); setAi("");
    } catch (e) {
      toast.error((e as ApiError).message ?? "Could not publish");
    }
  }

  return (
    <Card className="p-5">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="flex items-center gap-2 text-sm font-semibold">
          <Stethoscope className="h-4 w-4 text-primary" /> Diagnosis reports
        </h3>
        {canDiagnose && (
          <Button size="sm" onClick={() => setOpen(true)}><Plus className="h-3.5 w-3.5" /> Add diagnosis</Button>
        )}
      </div>

      {isLoading ? (
        <div className="h-16 animate-pulse rounded-lg bg-muted/50" />
      ) : items.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          {canDiagnose ? "No diagnosis yet — run the AI analysis and publish your report."
            : "No diagnosis reports yet. Your doctor's findings will appear here."}
        </p>
      ) : (
        <ul className="space-y-3">
          {items.map((d) => (
            <li key={d.id} className="rounded-xl border p-4">
              <div className="flex items-center justify-between">
                <p className="text-sm font-semibold">{d.title}</p>
                <span className="text-xs text-muted-foreground">{new Date(d.createdAt).toLocaleDateString()}</span>
              </div>
              <p className="text-xs text-muted-foreground">by {d.doctorName}</p>
              {d.aiSummary && (
                <p className="mt-2 flex gap-1.5 rounded-lg bg-primary/5 px-3 py-2 text-xs text-muted-foreground">
                  <Sparkles className="mt-0.5 h-3 w-3 shrink-0 text-primary" /> {d.aiSummary}
                </p>
              )}
              <p className="mt-2 whitespace-pre-wrap text-sm">{d.report}</p>
              {d.txHash && <div className="mt-2"><BlockchainBadge hash={d.txHash} label="tx" /></div>}
            </li>
          ))}
        </ul>
      )}

      <Modal
        open={open}
        onOpenChange={setOpen}
        title="New diagnosis report"
        description="Analyze the record with the AI model, then write and publish your report."
        className="max-w-xl"
        footer={
          <>
            <Button variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button onClick={submit} disabled={add.isPending || !report.trim()}>
              {add.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Boxes className="h-4 w-4" />}
              Encrypt &amp; publish
            </Button>
          </>
        }
      >
        <div className="space-y-3">
          <div className="flex items-center gap-2">
            <Button variant="outline" size="sm" onClick={runAI} disabled={analyze.isPending}>
              {analyze.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              Run AI analysis
            </Button>
            <span className="text-xs text-muted-foreground">Sends the decrypted record to the AI model</span>
          </div>
          {ai && (
            <div className="flex gap-2 rounded-lg border bg-primary/5 px-3 py-2 text-sm">
              <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-primary" /><span>{ai}</span>
            </div>
          )}
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-muted-foreground">Report title</label>
            <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. ECG assessment" />
          </div>
          <div className="space-y-1.5">
            <label className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground"><FileText className="h-3.5 w-3.5" /> Diagnosis</label>
            <textarea
              value={report} onChange={(e) => setReport(e.target.value)} rows={6}
              placeholder="Findings, assessment, and recommendations…"
              className="w-full rounded-lg border border-input bg-background p-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
          </div>
        </div>
      </Modal>
    </Card>
  );
}
