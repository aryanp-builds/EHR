import { api, http } from "@/lib/api/http";
import { endpoints } from "@/lib/api/endpoints";
import type { AuditEvent, Paginated } from "@/types/api";

export interface AuditQuery {
  page?: number;
  pageSize?: number;
  action?: string;
  actorRole?: string;
  decision?: string;
  from?: string;
  to?: string;
  query?: string;
}

export const auditService = {
  list(params?: AuditQuery) {
    return api.get<Paginated<AuditEvent>>(endpoints.audit.list, { params });
  },

  /** Download a CSV export of the (filtered) audit log. */
  async export(params?: AuditQuery) {
    const res = await http.get(endpoints.audit.export, { params, responseType: "blob" });
    return res.data as Blob;
  },
};
