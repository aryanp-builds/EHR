"use client";

import { ShieldCheck, ShieldX, Stethoscope } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { EmptyState, BlockchainBadge } from "@/components/shared";
import { useAccessRequests, useAccessActions } from "@/features/access/api";
import { initials } from "@/lib/utils";
import type { AccessRequest } from "@/types/api";

export function GrantAccess() {
  const { data, isLoading } = useAccessRequests({ status: "approved", pageSize: 100 });
  const { revoke } = useAccessActions();
  const grants = data?.items ?? [];

  // group active grants by record
  const byRecord = grants.reduce<Record<string, { title: string; items: AccessRequest[] }>>((acc, g) => {
    const key = g.recordId;
    (acc[key] ??= { title: g.recordTitle ?? g.recordId, items: [] }).items.push(g);
    return acc;
  }, {});

  async function onRevoke(id: string) {
    try {
      await revoke.mutateAsync(id);
      toast.success("Access revoked — recorded on-chain");
    } catch {
      toast.error("Revoke failed");
    }
  }

  if (!isLoading && grants.length === 0) {
    return (
      <EmptyState
        icon={ShieldCheck}
        title="No active grants"
        description="When you approve an access request, the provider appears here. You can revoke anytime — it's enforced by the smart contract."
      />
    );
  }

  return (
    <div className="space-y-5">
      <Card className="flex items-start gap-3 border-primary/20 bg-primary/5 p-4">
        <ShieldCheck className="mt-0.5 h-5 w-5 text-primary" />
        <p className="text-sm text-muted-foreground">
          You are the owner of every record. Grants are enforced by the on-chain access-control contract —
          revoking here immediately removes a provider's ability to decrypt.
        </p>
      </Card>

      {Object.entries(byRecord).map(([recordId, group]) => (
        <Card key={recordId} className="p-5">
          <h3 className="mb-3 text-sm font-semibold">{group.title}</h3>
          <ul className="space-y-2">
            {group.items.map((g) => (
              <li key={g.id} className="flex items-center gap-3 rounded-xl border p-3">
                <Avatar><AvatarFallback>{initials(g.requesterName)}</AvatarFallback></Avatar>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{g.requesterName}</p>
                  <p className="flex items-center gap-1.5 text-xs capitalize text-muted-foreground">
                    <Stethoscope className="h-3 w-3" /> {g.requesterRole}
                    {g.decidedAt && <> · granted {new Date(g.decidedAt).toLocaleDateString()}</>}
                  </p>
                </div>
                <BlockchainBadge hash={g.txHash} className="hidden sm:inline-flex" />
                <Button size="sm" variant="ghost" className="text-destructive" onClick={() => onRevoke(g.id)} disabled={revoke.isPending}>
                  <ShieldX className="h-3.5 w-3.5" /> Revoke
                </Button>
              </li>
            ))}
          </ul>
        </Card>
      ))}
    </div>
  );
}
