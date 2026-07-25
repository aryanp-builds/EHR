import { PageHeader } from "@/components/shared";
import { AccessRequests } from "@/features/access/components/access-requests";

export default function AccessRequestsPage() {
  return (
    <>
      <PageHeader title="Access requests" description="Review and decide who may access your records — every decision is recorded on-chain." />
      <AccessRequests />
    </>
  );
}
