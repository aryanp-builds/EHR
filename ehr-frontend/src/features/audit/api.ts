"use client";

import { useQuery, keepPreviousData } from "@tanstack/react-query";
import { auditService, type AuditQuery } from "@/lib/api/services/audit.service";
import { qk } from "@/lib/api/query-keys";

export function useAudit(params: AuditQuery) {
  return useQuery({
    queryKey: qk.audit.list(params),
    queryFn: () => auditService.list(params),
    placeholderData: keepPreviousData,
  });
}

export async function exportAudit(params: AuditQuery) {
  const blob = await auditService.export(params);
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `audit-log-${new Date().toISOString().slice(0, 10)}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}
