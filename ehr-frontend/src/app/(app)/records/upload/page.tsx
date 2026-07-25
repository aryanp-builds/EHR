import { PageHeader } from "@/components/shared";
import { UploadFlow } from "@/features/records/components/upload-flow";

export default function UploadPage() {
  return (
    <>
      <PageHeader
        title="Upload medical record"
        description="Your file is encrypted, stored on IPFS, and anchored to the blockchain."
      />
      <UploadFlow />
    </>
  );
}
