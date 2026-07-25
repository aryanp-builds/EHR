import { PageHeader } from "@/components/shared";
import { GrantAccess } from "@/features/access/components/grant-access";

export default function GrantAccessPage() {
  return (
    <>
      <PageHeader title="Grant access" description="Control which providers may decrypt your records." />
      <GrantAccess />
    </>
  );
}
