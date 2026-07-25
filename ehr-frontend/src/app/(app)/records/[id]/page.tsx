import { RecordDetails } from "@/features/records/components/record-details";

export default async function RecordPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <RecordDetails id={id} />;
}
