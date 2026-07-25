/**
 * Shared domain types for the EHR platform.
 * These mirror the FastAPI response models — adjust field names to match your
 * OpenAPI schema; every screen consumes these through the service layer.
 */

export type Role = "patient" | "doctor" | "admin" | "nurse" | "lab";

export interface User {
  id: string;
  name: string;
  email: string;
  role: Role;
  hospital?: string;
  department?: string;
  specialization?: string;
  avatarUrl?: string;
  blockchainId?: string; // on-chain identity / enrollment id
  attributes?: string[]; // ABAC attributes
  permissions?: string[];
  createdAt?: string;
}

export interface AuthTokens {
  accessToken: string;
  refreshToken: string;
  tokenType?: string;
  expiresIn?: number;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  role: Role;
  name: string;
  email: string;
  phone?: string;
  password: string;
  // professional
  registrationNumber?: string;
  specialization?: string;
  department?: string;
  hospital?: string;
  yearsOfExperience?: number;
  licenseExpiry?: string;
}

export type EncryptionStatus = "pending" | "encrypting" | "encrypted" | "failed";
export type IpfsStatus = "pending" | "uploading" | "stored" | "failed";
export type TxStatus = "pending" | "submitted" | "confirmed" | "failed";

export interface MedicalRecord {
  id: string;
  title: string;
  category?: string;
  patientId: string;
  patientName?: string;
  fileType?: string;
  sizeBytes?: number;
  createdAt: string;
  encryptionStatus: EncryptionStatus;
  ipfsStatus: IpfsStatus;
  ipfsCid?: string;
  txStatus: TxStatus;
  txHash?: string;
  grantedDoctors?: string[];
}

export interface Diagnosis {
  id: string;
  recordId: string;
  title: string;
  doctorName: string;
  aiSummary?: string;
  report: string;
  txHash?: string;
  cid?: string;
  createdAt: string;
}

export interface AccessRequest {
  id: string;
  recordId: string;
  recordTitle?: string;
  requesterId: string;
  requesterName: string;
  requesterRole: Role;
  patientId: string;
  status: "pending" | "approved" | "denied" | "revoked";
  reason?: string;
  requestedAt: string;
  decidedAt?: string;
  txHash?: string;
}

export interface AuditEvent {
  id: string;
  action: string; // e.g. "RECORD_UPLOAD", "ACCESS_GRANTED"
  actorId: string;
  actorName?: string;
  actorRole?: Role;
  target?: string;
  decision?: "ALLOW" | "DENY" | "INFO";
  txHash?: string;
  blockNumber?: number;
  timestamp: string;
  metadata?: Record<string, unknown>;
}

export interface Block {
  number: number;
  hash: string;
  previousHash: string;
  txCount: number;
  timestamp: string;
  transactions?: BlockchainTx[];
}

export interface BlockchainTx {
  hash: string;
  type: string;
  status: TxStatus;
  from?: string;
  blockNumber?: number;
  timestamp: string;
}

export interface BlockchainHealth {
  status: "healthy" | "degraded" | "down";
  peers: number;
  blockHeight: number;
  chaincode?: string;
  consensus?: string;
}

export interface DashboardStats {
  totalRecords?: number;
  totalPatients?: number;
  totalDoctors?: number;
  totalHospitals?: number;
  totalTransactions?: number;
  storageUsedBytes?: number;
  storageQuotaBytes?: number;
  pendingRequests?: number;
  series?: { label: string; value: number }[];
}

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
}
