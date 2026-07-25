"use client";

import { useAuth } from "@/features/auth/use-auth";
import { PatientDashboard } from "@/features/dashboard/patient-dashboard";
import { DoctorDashboard } from "@/features/dashboard/doctor-dashboard";
import { AdminDashboard } from "@/features/dashboard/admin-dashboard";

export default function DashboardPage() {
  const { user } = useAuth();
  if (!user) return null;

  switch (user.role) {
    case "patient":
      return <PatientDashboard />;
    case "admin":
      return <AdminDashboard />;
    default: // doctor, nurse, lab share the clinician workspace
      return <DoctorDashboard />;
  }
}
