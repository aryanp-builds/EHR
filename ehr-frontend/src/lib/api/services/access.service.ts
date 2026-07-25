import { api } from "@/lib/api/http";
import { endpoints } from "@/lib/api/endpoints";
import type { AccessRequest, Paginated } from "@/types/api";

export const accessService = {
  requests(params?: { status?: string; page?: number; pageSize?: number }) {
    return api.get<Paginated<AccessRequest>>(endpoints.access.requests, { params });
  },

  request(body: { recordId: string; patientId?: string; reason?: string }) {
    return api.post<AccessRequest>(endpoints.access.request, body);
  },

  grant(id: string) {
    return api.post<AccessRequest>(endpoints.access.grant(id));
  },

  deny(id: string, reason?: string) {
    return api.post<AccessRequest>(endpoints.access.deny(id), { reason });
  },

  revoke(id: string) {
    return api.post<AccessRequest>(endpoints.access.revoke(id));
  },

  grantsForRecord(recordId: string) {
    return api.get<AccessRequest[]>(endpoints.access.grantedFor(recordId));
  },
};
