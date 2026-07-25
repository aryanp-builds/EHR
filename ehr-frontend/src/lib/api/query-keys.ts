/** Centralized TanStack Query keys for cache consistency & invalidation. */
export const qk = {
  auth: { me: ["auth", "me"] as const },
  stats: { dashboard: ["stats", "dashboard"] as const },
  records: {
    all: ["records"] as const,
    list: (params?: unknown) => ["records", "list", params] as const,
    detail: (id: string) => ["records", "detail", id] as const,
    status: (id: string) => ["records", "status", id] as const,
  },
  access: {
    all: ["access"] as const,
    requests: (params?: unknown) => ["access", "requests", params] as const,
    grants: (recordId: string) => ["access", "grants", recordId] as const,
  },
  audit: {
    all: ["audit"] as const,
    list: (params?: unknown) => ["audit", "list", params] as const,
  },
  blockchain: {
    health: ["blockchain", "health"] as const,
    blocks: (params?: unknown) => ["blockchain", "blocks", params] as const,
    transactions: (params?: unknown) => ["blockchain", "transactions", params] as const,
    verify: (recordId: string) => ["blockchain", "verify", recordId] as const,
  },
};
