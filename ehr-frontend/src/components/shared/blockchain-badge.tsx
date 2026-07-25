"use client";

import { useState } from "react";
import { Boxes, Check, Copy } from "lucide-react";
import { cn, truncateHash, copyToClipboard } from "@/lib/utils";

interface Props {
  hash?: string | null;
  label?: string;
  className?: string;
}

/** Monospace on-chain hash / CID chip with one-click copy. */
export function BlockchainBadge({ hash, label = "tx", className }: Props) {
  const [copied, setCopied] = useState(false);
  if (!hash) return <span className="text-xs text-muted-foreground">—</span>;

  async function onCopy() {
    if (await copyToClipboard(hash!)) {
      setCopied(true);
      setTimeout(() => setCopied(false), 1200);
    }
  }

  return (
    <button
      type="button"
      onClick={onCopy}
      title={hash}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-md border bg-muted/50 px-2 py-1 font-mono text-xs text-foreground transition-colors hover:bg-muted",
        className,
      )}
    >
      <Boxes className="h-3 w-3 text-primary" />
      <span className="text-muted-foreground">{label}:</span>
      {truncateHash(hash, 8, 6)}
      {copied ? <Check className="h-3 w-3 text-success" /> : <Copy className="h-3 w-3 opacity-60" />}
    </button>
  );
}
