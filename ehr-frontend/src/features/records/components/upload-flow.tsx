"use client";

import { useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion } from "framer-motion";
import {
  Lock, Cloud, Boxes, CheckCircle2, Loader2, ArrowRight, FileCheck2,
} from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import {
  UploadDropzone, BlockchainBadge, EncryptionBadge, IpfsBadge, TxBadge,
} from "@/components/shared";
import { useUploadRecord, useRecordStatus } from "@/features/records/api";
import type { MedicalRecord } from "@/types/api";
import type { ApiError } from "@/lib/api/http";
import { cn } from "@/lib/utils";

type Stage = "form" | "processing" | "done";

export function UploadFlow() {
  const [stage, setStage] = useState<Stage>("form");
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("");
  const [progress, setProgress] = useState(0);
  const [record, setRecord] = useState<MedicalRecord | null>(null);

  const upload = useUploadRecord();
  const status = useRecordStatus(record?.id ?? "", stage === "processing");
  const live = status.data ?? record;

  const settled =
    live?.encryptionStatus === "encrypted" &&
    live?.ipfsStatus === "stored" &&
    live?.txStatus === "confirmed";
  if (stage === "processing" && settled) setStage("done");

  async function start() {
    if (!file || !title) {
      toast.error("Add a file and a title");
      return;
    }
    try {
      const rec = await upload.mutateAsync({ file, title, category, onProgress: setProgress });
      setRecord(rec);
      setStage("processing");
    } catch (e) {
      toast.error((e as ApiError).message ?? "Upload failed");
    }
  }

  function reset() {
    setStage("form"); setFile(null); setTitle(""); setCategory("");
    setProgress(0); setRecord(null);
  }

  return (
    <div className="mx-auto max-w-2xl">
      <AnimatePresence mode="wait">
        {stage === "form" && (
          <motion.div key="form" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
            <Card className="p-6">
              <UploadDropzone file={file} onFile={setFile} onClear={() => setFile(null)} maxSizeMb={25} />
              <div className="mt-5 grid gap-4">
                <div className="space-y-1.5">
                  <Label>Record title</Label>
                  <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. MRI Brain Scan — 2026" />
                </div>
                <div className="space-y-1.5">
                  <Label>Category</Label>
                  <Input value={category} onChange={(e) => setCategory(e.target.value)} placeholder="Radiology, Lab report, Prescription…" />
                </div>
              </div>
              <div className="mt-6 flex items-center justify-between">
                <p className="text-xs text-muted-foreground">Encrypted → IPFS → blockchain, in one step.</p>
                <Button onClick={start} disabled={!file || !title || upload.isPending}>
                  {upload.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowRight className="h-4 w-4" />}
                  Encrypt &amp; upload
                </Button>
              </div>
              {upload.isPending && <Progress value={progress} className="mt-4" />}
            </Card>
          </motion.div>
        )}

        {stage === "processing" && (
          <motion.div key="proc" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            <Card className="p-6">
              <h3 className="text-lg font-semibold">Securing your record</h3>
              <p className="text-sm text-muted-foreground">Watching the on-chain pipeline in real time.</p>
              <div className="mt-6 space-y-3">
                <PipelineRow icon={Lock} title="Encryption" done={live?.encryptionStatus === "encrypted"}
                  active={live?.encryptionStatus === "encrypting"} badge={live && <EncryptionBadge status={live.encryptionStatus} />} />
                <PipelineRow icon={Cloud} title="IPFS storage" done={live?.ipfsStatus === "stored"}
                  active={live?.ipfsStatus === "uploading"} badge={live && <IpfsBadge status={live.ipfsStatus} />} />
                <PipelineRow icon={Boxes} title="Blockchain transaction" done={live?.txStatus === "confirmed"}
                  active={live?.txStatus === "submitted"} badge={live && <TxBadge status={live.txStatus} />} />
              </div>
            </Card>
          </motion.div>
        )}

        {stage === "done" && live && (
          <motion.div key="done" initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }}>
            <Card className="p-8 text-center">
              <motion.div
                initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ type: "spring", stiffness: 220, damping: 16 }}
                className="mx-auto grid h-16 w-16 place-items-center rounded-full bg-success/12 text-success"
              >
                <CheckCircle2 className="h-9 w-9" />
              </motion.div>
              <h3 className="mt-4 text-xl font-bold">Record stored on-chain</h3>
              <p className="mt-1 text-sm text-muted-foreground">
                “{live.title}” is encrypted, on IPFS, and anchored to the ledger.
              </p>

              <div className="mt-6 space-y-3 text-left">
                <HashCard label="Transaction hash" value={live.txHash} icon={Boxes} />
                <HashCard label="IPFS content ID" value={live.ipfsCid} icon={Cloud} />
              </div>

              <div className="mt-6 flex justify-center gap-2">
                <Button asChild variant="outline"><Link href={`/records/${live.id}`}><FileCheck2 className="h-4 w-4" /> View record</Link></Button>
                <Button onClick={reset}>Upload another</Button>
              </div>
            </Card>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function PipelineRow({ icon: Icon, title, done, active, badge }: {
  icon: typeof Lock; title: string; done?: boolean; active?: boolean; badge?: React.ReactNode;
}) {
  return (
    <div className={cn("flex items-center gap-3 rounded-xl border p-4 transition-colors",
      done ? "border-success/30 bg-success/5" : active ? "border-primary/30 bg-primary/5" : "bg-card")}>
      <div className={cn("grid h-10 w-10 place-items-center rounded-lg",
        done ? "bg-success/12 text-success" : "bg-primary/10 text-primary")}>
        {active ? <Loader2 className="h-5 w-5 animate-spin" /> : done ? <CheckCircle2 className="h-5 w-5" /> : <Icon className="h-5 w-5" />}
      </div>
      <p className="flex-1 text-sm font-medium">{title}</p>
      {badge}
    </div>
  );
}

function HashCard({ label, value, icon: Icon }: { label: string; value?: string | null; icon: typeof Boxes }) {
  return (
    <div className="rounded-xl border bg-muted/30 p-4">
      <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
        <Icon className="h-3.5 w-3.5" /> {label}
      </div>
      <div className="mt-2"><BlockchainBadge hash={value} label="hash" /></div>
    </div>
  );
}
