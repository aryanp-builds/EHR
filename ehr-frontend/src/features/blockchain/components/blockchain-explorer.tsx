"use client";

import { motion } from "framer-motion";
import { Boxes, Activity, Users, FileCode2, Link2, ArrowRight } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import {
  StatCard, DataTable, BlockchainBadge, TxBadge, EmptyState, type Column,
} from "@/components/shared";
import { useBlocks, useTransactions, useChainHealth } from "@/features/blockchain/api";
import { truncateHash } from "@/lib/utils";
import type { Block, BlockchainTx } from "@/types/api";

export function BlockchainExplorer() {
  const health = useChainHealth();
  const blocks = useBlocks({ pageSize: 8 });
  const txs = useTransactions({ pageSize: 12 });

  const h = health.data;
  const blockList = blocks.data?.items ?? [];

  const txCols: Column<BlockchainTx>[] = [
    { key: "hash", header: "Transaction", cell: (t) => <BlockchainBadge hash={t.hash} label="tx" /> },
    { key: "type", header: "Type", cell: (t) => <Badge variant="secondary">{t.type}</Badge> },
    { key: "status", header: "Status", cell: (t) => <TxBadge status={t.status} /> },
    { key: "block", header: "Block", cell: (t) => <span className="font-mono text-xs">#{t.blockNumber ?? "—"}</span> },
    { key: "time", header: "Time", align: "right", cell: (t) => <span className="text-sm text-muted-foreground">{new Date(t.timestamp).toLocaleTimeString()}</span> },
  ];

  return (
    <div className="space-y-6">
      {/* health */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard label="Network status" value={h?.status ?? "…"} icon={Activity}
          accent={h?.status === "healthy" ? "success" : "warning"} />
        <StatCard label="Block height" value={h?.blockHeight?.toLocaleString() ?? "—"} icon={Boxes} accent="primary" />
        <StatCard label="Active peers" value={h?.peers ?? "—"} icon={Users} accent="primary" />
        <StatCard label="Smart contract" value={h?.chaincode ?? "ehr-cc"} icon={FileCode2} accent="success" />
      </div>

      {/* interactive chain */}
      <div>
        <h2 className="mb-3 text-lg font-semibold">Recent blocks</h2>
        {blockList.length ? (
          <div className="flex gap-3 overflow-x-auto pb-3 scrollbar-thin">
            {blockList.map((b: Block, i: number) => (
              <div key={b.hash} className="flex items-center gap-3">
                <motion.div
                  initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }}
                >
                  <Card className="w-52 shrink-0 p-4 transition-shadow hover:shadow-glow">
                    <div className="flex items-center justify-between">
                      <span className="grid h-9 w-9 place-items-center rounded-lg bg-primary/10 text-primary"><Boxes className="h-4 w-4" /></span>
                      <span className="font-mono text-xs text-muted-foreground">#{b.number}</span>
                    </div>
                    <p className="mt-3 font-mono text-xs">{truncateHash(b.hash, 10, 6)}</p>
                    <div className="mt-2 flex items-center justify-between text-xs text-muted-foreground">
                      <span>{b.txCount} tx</span>
                      <span>{new Date(b.timestamp).toLocaleTimeString()}</span>
                    </div>
                  </Card>
                </motion.div>
                {i < blockList.length - 1 && <Link2 className="h-4 w-4 shrink-0 text-muted-foreground" />}
              </div>
            ))}
          </div>
        ) : (
          <EmptyState icon={Boxes} title="No blocks yet" className="py-10" />
        )}
      </div>

      {/* transactions */}
      <div>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-semibold">Recent transactions</h2>
          {txs.data?.total ? <span className="text-sm text-muted-foreground">{txs.data.total.toLocaleString()} total</span> : null}
        </div>
        <DataTable columns={txCols} rows={txs.data?.items ?? []} rowKey={(t) => t.hash} isLoading={txs.isLoading}
          emptyTitle="No transactions" emptyDescription="Ledger activity will appear here in real time." />
      </div>
    </div>
  );
}
