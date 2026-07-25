/**
 * Every backend path lives here — the ONLY file to edit when your FastAPI
 * routes differ. Services and hooks reference these, never raw strings.
 */
export const endpoints = {
  auth: {
    login: "/auth/login",
    register: "/auth/register",
    refresh: "/auth/refresh",
    logout: "/auth/logout",
    me: "/auth/me",
  },
  users: {
    list: "/users",
    byId: (id: string) => `/users/${id}`,
    updateProfile: "/users/me",
  },
  records: {
    list: "/records",
    byId: (id: string) => `/records/${id}`,
    upload: "/records/upload",
    // status polling for the encrypt -> IPFS -> blockchain pipeline
    status: (id: string) => `/records/${id}/status`,
    // decrypted content, served access-gated by the backend
    content: (id: string) => `/records/${id}/content`,
    // diagnosis-report cycle (workflow steps 10-18)
    analyze: (id: string) => `/records/${id}/analyze`,
    diagnosis: (id: string) => `/records/${id}/diagnosis`,
  },
  access: {
    requests: "/access/requests",
    request: "/access/request",
    grant: (id: string) => `/access/requests/${id}/grant`,
    deny: (id: string) => `/access/requests/${id}/deny`,
    revoke: (id: string) => `/access/requests/${id}/revoke`,
    grantedFor: (recordId: string) => `/access/records/${recordId}/grants`,
  },
  audit: {
    list: "/audit",
    export: "/audit/export",
  },
  blockchain: {
    health: "/blockchain/health",
    blocks: "/blockchain/blocks",
    transactions: "/blockchain/transactions",
    tx: (hash: string) => `/blockchain/transactions/${hash}`,
    verify: (recordId: string) => `/blockchain/verify/${recordId}`,
  },
  stats: {
    dashboard: "/stats/dashboard",
  },
  directory: {
    patients: "/directory/patients",
  },
} as const;
