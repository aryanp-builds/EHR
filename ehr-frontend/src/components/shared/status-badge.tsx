import {
  ShieldCheck, ShieldAlert, Lock, LoaderCircle, CloudUpload, Cloud,
  CircleCheck, CircleX, CircleDashed, type LucideIcon,
} from "lucide-react";
import { Badge, type BadgeProps } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { EncryptionStatus, IpfsStatus, TxStatus } from "@/types/api";

type Variant = NonNullable<BadgeProps["variant"]>;
interface Meta { label: string; icon: LucideIcon; variant: Variant; spin?: boolean }

const ENCRYPTION: Record<EncryptionStatus, Meta> = {
  pending: { label: "Pending", icon: CircleDashed, variant: "secondary" },
  encrypting: { label: "Encrypting", icon: LoaderCircle, variant: "warning", spin: true },
  encrypted: { label: "Encrypted", icon: Lock, variant: "success" },
  failed: { label: "Failed", icon: ShieldAlert, variant: "destructive" },
};
const IPFS: Record<IpfsStatus, Meta> = {
  pending: { label: "Queued", icon: CircleDashed, variant: "secondary" },
  uploading: { label: "Uploading", icon: CloudUpload, variant: "warning", spin: true },
  stored: { label: "On IPFS", icon: Cloud, variant: "success" },
  failed: { label: "Failed", icon: CircleX, variant: "destructive" },
};
const TX: Record<TxStatus, Meta> = {
  pending: { label: "Pending", icon: CircleDashed, variant: "secondary" },
  submitted: { label: "Submitted", icon: LoaderCircle, variant: "warning", spin: true },
  confirmed: { label: "Confirmed", icon: CircleCheck, variant: "success" },
  failed: { label: "Failed", icon: CircleX, variant: "destructive" },
};

function Pill({ meta }: { meta: Meta }) {
  const Icon = meta.icon;
  return (
    <Badge variant={meta.variant}>
      <Icon className={cn("h-3 w-3", meta.spin && "animate-spin")} />
      {meta.label}
    </Badge>
  );
}

export const EncryptionBadge = ({ status }: { status: EncryptionStatus }) => <Pill meta={ENCRYPTION[status]} />;
export const IpfsBadge = ({ status }: { status: IpfsStatus }) => <Pill meta={IPFS[status]} />;
export const TxBadge = ({ status }: { status: TxStatus }) => <Pill meta={TX[status]} />;

export function VerifiedBadge({ verified }: { verified?: boolean }) {
  return verified ? (
    <Badge variant="success"><ShieldCheck className="h-3 w-3" /> Verified on-chain</Badge>
  ) : (
    <Badge variant="secondary"><ShieldAlert className="h-3 w-3" /> Unverified</Badge>
  );
}
