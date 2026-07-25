"use client";

import { useQuery } from "@tanstack/react-query";
import { statsService, blockchainService } from "@/lib/api/services/blockchain.service";
import { auditService } from "@/lib/api/services/audit.service";
import { qk } from "@/lib/api/query-keys";

export function useDashboardStats() {
  return useQuery({ queryKey: qk.stats.dashboard, queryFn: () => statsService.dashboard() });
}

export function useBlockchainHealth() {
  return useQuery({
    queryKey: qk.blockchain.health,
    queryFn: () => blockchainService.health(),
    refetchInterval: 30_000,
  });
}

export function useRecentAudit(pageSize = 8) {
  return useQuery({
    queryKey: qk.audit.list({ pageSize }),
    queryFn: () => auditService.list({ pageSize, page: 1 }),
  });
}
