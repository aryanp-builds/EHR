import type { Metadata } from "next";
import { RegisterWizard } from "@/features/auth/components/register-wizard";

export const metadata: Metadata = { title: "Create identity" };

export default function RegisterPage() {
  return (
    <div className="w-full max-w-4xl">
      <div className="mb-6 text-center">
        <h1 className="text-2xl font-bold tracking-tight">Create your blockchain identity</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Register, get attributes assigned, and generate your access policy — all on-chain.
        </p>
      </div>
      <RegisterWizard />
    </div>
  );
}
