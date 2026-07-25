import type { Role } from "@/types/api";

export const siteConfig = {
  name: "MedLedger",
  tagline: "Blockchain EHR Platform",
  description:
    "Hybrid blockchain-based Electronic Health Record management with attribute-based access control.",
};

export interface NavItem {
  title: string;
  href: string;
  icon: string; // lucide icon name, resolved in the Sidebar
  roles: Role[];
}

/** Role-aware navigation used by the app-shell sidebar (Phase 3). */
export const navigation: NavItem[] = [
  { title: "Dashboard", href: "/dashboard", icon: "LayoutDashboard", roles: ["patient", "doctor", "admin", "nurse", "lab"] },
  { title: "Medical Records", href: "/records", icon: "FileText", roles: ["patient", "doctor", "nurse", "lab"] },
  { title: "Upload Record", href: "/records/upload", icon: "UploadCloud", roles: ["patient", "doctor", "lab"] },
  { title: "Grant Access", href: "/access/grants", icon: "ShieldCheck", roles: ["patient"] },
  { title: "Access Requests", href: "/access/requests", icon: "KeyRound", roles: ["doctor", "patient", "nurse"] },
  // Oversight tools are administrator-only. Patients see their own record's
  // access history on the record page; they don't get the system-wide log.
  { title: "Audit Logs", href: "/audit", icon: "ScrollText", roles: ["admin"] },
  { title: "Blockchain", href: "/blockchain", icon: "Boxes", roles: ["admin"] },
  { title: "Profile", href: "/profile", icon: "UserCircle", roles: ["patient", "doctor", "admin", "nurse", "lab"] },
  { title: "Settings", href: "/settings", icon: "Settings", roles: ["patient", "doctor", "admin", "nurse", "lab"] },
];

export const roleLabels: Record<Role, string> = {
  patient: "Patient",
  doctor: "Doctor",
  admin: "Administrator",
  nurse: "Nurse",
  lab: "Lab Technician",
};
