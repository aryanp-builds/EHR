import type { Role } from "@/types/api";

export interface RoleDef {
  value: Role;
  label: string;
  icon: string; // lucide name
  description: string;
  professional: boolean;
  /** ABAC permission matrix shown in the live policy preview. */
  permissions: Record<string, boolean>;
}

export const PERMISSION_KEYS = [
  "View Records (with consent)",
  "Add Diagnosis Reports",
  "Grant / Revoke Consent",
  "Audit & Ledger Oversight",
] as const;

export const ROLE_DEFS: RoleDef[] = [
  {
    value: "doctor",
    label: "Doctor",
    icon: "Stethoscope",
    description: "Request consented access to records and publish encrypted diagnosis reports.",
    professional: true,
    permissions: { "View Records (with consent)": true, "Add Diagnosis Reports": true, "Grant / Revoke Consent": false, "Audit & Ledger Oversight": false },
  },
  {
    value: "nurse",
    label: "Nurse",
    icon: "HeartPulse",
    description: "Monitor vitals and add observations to records the patient has consented to.",
    professional: true,
    permissions: { "View Records (with consent)": true, "Add Diagnosis Reports": true, "Grant / Revoke Consent": false, "Audit & Ledger Oversight": false },
  },
  {
    value: "patient",
    label: "Patient",
    icon: "User",
    description: "Own your medical history and control cryptographic access to your records.",
    professional: false,
    permissions: { "View Records (with consent)": true, "Add Diagnosis Reports": false, "Grant / Revoke Consent": true, "Audit & Ledger Oversight": false },
  },
  {
    value: "lab",
    label: "Lab Technician",
    icon: "FlaskConical",
    description: "Perform diagnostics and publish encrypted lab result reports on consent.",
    professional: true,
    permissions: { "View Records (with consent)": true, "Add Diagnosis Reports": true, "Grant / Revoke Consent": false, "Audit & Ledger Oversight": false },
  },
  {
    value: "admin",
    label: "Administrator",
    icon: "ShieldHalf",
    description: "Oversight only: view the immutable audit log and the blockchain ledger.",
    professional: true,
    permissions: { "View Records (with consent)": false, "Add Diagnosis Reports": false, "Grant / Revoke Consent": false, "Audit & Ledger Oversight": true },
  },
];

export const SPECIALIZATIONS = [
  "Cardiology", "Neurology", "Oncology", "Radiology", "Pediatrics",
  "Orthopedics", "General Medicine", "Pathology", "Emergency Medicine",
];
