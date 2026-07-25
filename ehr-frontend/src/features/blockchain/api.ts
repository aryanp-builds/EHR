"use client";

import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { blockchainService } from "@/lib/api/services/blockchain.service";
import { qk } from "@/lib/api/query-keys";

export function useBlocks(params?: { page?: number; pageSize?: number }) {
  return useQuery({
    queryKey: qk.blockchain.blocks(params),
    queryFn: () => blockchainService.blocks(params),
    placeholderData: keepPreviousData,
    refetchInterval: 15_000,
  });
}

export function useTransactions(params?: { page?: number; pageSize?: number }) {
  return useQuery({
    queryKey: qk.blockchain.transactions(params),
    queryFn: () => blockchainService.transactions(params),
    placeholderData: keepPreviousData,
    refetchInterval: 15_000,
  });
}

export function useChainHealth() {
  return useQuery({
    queryKey: qk.blockchain.health,
    queryFn: () => blockchainService.health(),
    refetchInterval: 20_000,
  });
}
