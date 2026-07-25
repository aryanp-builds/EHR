import { PageHeader } from "@/components/shared";
import { RecordsList } from "@/features/records/components/records-list";

export default function RecordsPage() {
  return (
    <>
      <PageHeader title="Medical records" description="Browse, verify, and manage your encrypted records." />
      <RecordsList />
    </>
  );
}
