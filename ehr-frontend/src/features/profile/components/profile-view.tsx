"use client";

import { Building2, Mail, IdCard, Boxes, ShieldCheck, Stethoscope } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Separator } from "@/components/ui/separator";
import { PermissionBadge, BlockchainBadge } from "@/components/shared";
import { useAuth } from "@/features/auth/use-auth";
import { roleLabels } from "@/config/site";
import { initials } from "@/lib/utils";
import { ROLE_DEFS } from "@/features/auth/constants";

export function ProfileView() {
  const { user } = useAuth();
  if (!user) return null;

  const def = ROLE_DEFS.find((r) => r.value === user.role);
  const permissions = def?.permissions ?? {};
  const attributes = user.attributes ?? [
    user.role, user.hospital, user.specialization,
  ].filter(Boolean) as string[];

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      {/* identity card */}
      <Card className="p-6 lg:col-span-1">
        <div className="flex flex-col items-center text-center">
          <Avatar className="h-24 w-24 text-2xl">
            {user.avatarUrl && <AvatarImage src={user.avatarUrl} alt={user.name} />}
            <AvatarFallback>{initials(user.name)}</AvatarFallback>
          </Avatar>
          <h2 className="mt-4 text-xl font-bold">{user.name}</h2>
          <Badge className="mt-2">{roleLabels[user.role]}</Badge>
        </div>
        <Separator className="my-5" />
        <dl className="space-y-3 text-sm">
          <Row icon={Mail} label="Email" value={user.email} />
          <Row icon={Building2} label="Hospital" value={user.hospital} />
          <Row icon={Stethoscope} label="Specialization" value={user.specialization} />
        </dl>
      </Card>

      {/* blockchain identity + attributes + permissions */}
      <div className="space-y-6 lg:col-span-2">
        <Card className="p-6">
          <h3 className="mb-4 flex items-center gap-2 text-sm font-semibold"><Boxes className="h-4 w-4 text-primary" /> Blockchain identity</h3>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <p className="text-xs text-muted-foreground">Enrollment ID</p>
              <div className="mt-1"><BlockchainBadge hash={user.blockchainId} label="id" /></div>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">MSP</p>
              <p className="mt-1.5 font-mono text-sm">{user.hospital ? `${user.hospital.replace(/\s+/g, "")}MSP` : "OrgMSP"}</p>
            </div>
          </div>
          <div className="mt-5">
            <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-muted-foreground"><IdCard className="h-3.5 w-3.5" /> Attributes</p>
            <div className="flex flex-wrap gap-2">
              {attributes.length ? attributes.map((a) => (
                <span key={a} className="rounded-lg bg-accent px-2.5 py-1 text-xs font-medium text-accent-foreground">{a}</span>
              )) : <span className="text-sm text-muted-foreground">No attributes assigned</span>}
            </div>
          </div>
        </Card>

        <Card className="p-6">
          <h3 className="mb-4 flex items-center gap-2 text-sm font-semibold"><ShieldCheck className="h-4 w-4 text-primary" /> On-chain permissions</h3>
          <div className="grid gap-2 sm:grid-cols-2">
            {Object.entries(permissions).map(([label, allowed]) => (
              <PermissionBadge key={label} label={label} allowed={allowed} />
            ))}
          </div>
          <p className="mt-4 rounded-lg border bg-muted/30 px-3 py-2 text-xs text-muted-foreground">
            Permissions are enforced by the access-control smart contract and cannot be changed from the client.
          </p>
        </Card>
      </div>
    </div>
  );
}

function Row({ icon: Icon, label, value }: { icon: typeof Mail; label: string; value?: string }) {
  return (
    <div className="flex items-center gap-3">
      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-muted text-muted-foreground"><Icon className="h-4 w-4" /></span>
      <div className="min-w-0">
        <dt className="text-xs text-muted-foreground">{label}</dt>
        <dd className="truncate text-sm font-medium">{value || "—"}</dd>
      </div>
    </div>
  );
}
