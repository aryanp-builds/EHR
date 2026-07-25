import { api } from "@/lib/api/http";
import { endpoints } from "@/lib/api/endpoints";
import type {
  Block,
  BlockchainHealth,
  BlockchainTx,
  DashboardStats,
  Paginated,
} from "@/types/api";

export const blockchainService = {
  health() {
    return api.get<BlockchainHealth>(endpoints.blockchain.health);
  },
  blocks(params?: { page?: number; pageSize?: number }) {
    return api.get<Paginated<Block>>(endpoints.blockchain.blocks, { params });
  },
  transactions(params?: { page?: number; pageSize?: number }) {
    return api.get<Paginated<BlockchainTx>>(endpoints.blockchain.transactions, { params });
  },
  tx(hash: string) {
    return api.get<BlockchainTx>(endpoints.blockchain.tx(hash));
  },
  verify(recordId: string) {
    return api.get<{ verified: boolean; txHash?: string; blockNumber?: number }>(
      endpoints.blockchain.verify(recordId),
    );
  },
};

export const statsService = {
  dashboard() {
    return api.get<DashboardStats>(endpoints.stats.dashboard);
  },
};
