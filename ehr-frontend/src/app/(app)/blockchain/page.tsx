import { PageHeader } from "@/components/shared";
import { BlockchainExplorer } from "@/features/blockchain/components/blockchain-explorer";

export default function BlockchainPage() {
  return (
    <>
      <PageHeader title="Blockchain explorer" description="Inspect blocks, transactions, and smart-contract activity in real time." />
      <BlockchainExplorer />
    </>
  );
}
