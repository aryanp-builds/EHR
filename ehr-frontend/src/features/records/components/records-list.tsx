"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { FileText, UploadCloud } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DataTable, SearchBar, EmptyState, EncryptionBadge, TxBadge, IpfsBadge,
  BlockchainBadge, type Column,
} from "@/components/shared";
import { useRecords } from "@/features/records/api";
import { formatBytes } from "@/lib/utils";
import type { MedicalRecord } from "@/types/api";

export function RecordsList() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const { data, isLoading } = useRecords({ query, pageSize: 50 });
  const rows = data?.items ?? [];

  const columns: Column<MedicalRecord>[] = [
    {
      key: "title", header: "Record",
      cell: (r) => (
        <div className="flex items-center gap-3">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-primary/10 text-primary">
            <FileText className="h-4 w-4" />
          </span>
          <div>
            <p className="font-medium">{r.title}</p>
            <p className="text-xs text-muted-foreground">
              {r.category ?? "General"} · {formatBytes(r.sizeBytes)} · {new Date(r.createdAt).toLocaleDateString()}
            </p>
          </div>
        </div>
      ),
    },
    { key: "enc", header: "Encryption", cell: (r) => <EncryptionBadge status={r.encryptionStatus} /> },
    { key: "ipfs", header: "IPFS", cell: (r) => <IpfsBadge status={r.ipfsStatus} /> },
    { key: "tx", header: "Ledger", cell: (r) => <TxBadge status={r.txStatus} /> },
    { key: "hash", header: "Transaction", cell: (r) => <BlockchainBadge hash={r.txHash} />, align: "right" },
  ];

  if (!isLoading && rows.length === 0 && !query) {
    return (
      <EmptyState
        icon={FileText}
        title="No records yet"
        description="Upload your first medical record to store it securely on-chain."
        action={<Button asChild><Link href="/records/upload"><UploadCloud className="h-4 w-4" /> Upload record</Link></Button>}
      />
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <SearchBar placeholder="Search records…" onSearch={setQuery} className="max-w-sm flex-1" />
        <Button asChild><Link href="/records/upload"><UploadCloud className="h-4 w-4" /> Upload</Link></Button>
      </div>
      <DataTable
        columns={columns}
        rows={rows}
        rowKey={(r) => r.id}
        isLoading={isLoading}
        emptyTitle="No matching records"
        onRowClick={(r) => router.push(`/records/${r.id}`)}
      />
    </div>
  );
}
