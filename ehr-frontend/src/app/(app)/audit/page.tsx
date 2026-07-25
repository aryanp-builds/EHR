import { PageHeader } from "@/components/shared";
import { AuditLog } from "@/features/audit/components/audit-log";

export default function AuditPage() {
  return (
    <>
      <PageHeader title="Audit logs" description="Immutable, tamper-evident trail of every action on the network." />
      <AuditLog />
    </>
  );
}
