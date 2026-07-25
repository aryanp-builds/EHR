"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { accessService } from "@/lib/api/services/access.service";
import { qk } from "@/lib/api/query-keys";

export function useAccessRequests(params?: { status?: string; page?: number; pageSize?: number }) {
  return useQuery({
    queryKey: qk.access.requests(params),
    queryFn: () => accessService.requests(params),
  });
}

export function useAccessActions() {
  const qc = useQueryClient();
  const invalidate = () => qc.invalidateQueries({ queryKey: qk.access.all });

  const grant = useMutation({ mutationFn: (id: string) => accessService.grant(id), onSuccess: invalidate });
  const deny = useMutation({
    mutationFn: (v: { id: string; reason?: string }) => accessService.deny(v.id, v.reason),
    onSuccess: invalidate,
  });
  const revoke = useMutation({ mutationFn: (id: string) => accessService.revoke(id), onSuccess: invalidate });
  const request = useMutation({
    mutationFn: (v: { recordId: string; patientId?: string; reason?: string }) => accessService.request(v),
    onSuccess: invalidate,
  });

  return { grant, deny, revoke, request };
}
