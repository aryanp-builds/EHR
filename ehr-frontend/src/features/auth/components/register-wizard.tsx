"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AnimatePresence, motion } from "framer-motion";
import {
  Stethoscope, HeartPulse, User, FlaskConical, ShieldHalf,
  ArrowLeft, ArrowRight, Check, Loader2, Boxes, type LucideIcon,
} from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";
import { useAuth } from "@/features/auth/use-auth";
import { AttributePreview } from "./attribute-preview";
import { ROLE_DEFS, SPECIALIZATIONS, type RoleDef } from "@/features/auth/constants";
import { personalSchema, professionalSchema } from "@/features/auth/schemas";
import type { ApiError } from "@/lib/api/http";
import type { RegisterPayload, Role } from "@/types/api";

const ICONS: Record<string, LucideIcon> = {
  Stethoscope, HeartPulse, User, FlaskConical, ShieldHalf,
};

interface WizardData {
  role: Role | "";
  name: string; email: string; phone: string; password: string; confirmPassword: string;
  registrationNumber: string; specialization: string; department: string;
  hospital: string; yearsOfExperience: string; licenseExpiry: string;
}
const EMPTY: WizardData = {
  role: "", name: "", email: "", phone: "", password: "", confirmPassword: "",
  registrationNumber: "", specialization: "Cardiology", department: "",
  hospital: "", yearsOfExperience: "", licenseExpiry: "",
};

export function RegisterWizard() {
  const router = useRouter();
  const { register: registerUser } = useAuth();
  const [data, setData] = useState<WizardData>(EMPTY);
  const [step, setStep] = useState(0);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);

  const def = ROLE_DEFS.find((r) => r.value === data.role);
  const professional = def?.professional ?? false;

  const steps = useMemo(() => {
    const s = ["Role", "Personal"];
    if (professional) s.push("Professional");
    return [...s, "Review", "Enroll"];
  }, [professional]);
  const current = steps[step];

  const set = (k: keyof WizardData) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setData((d) => ({ ...d, [k]: e.target.value }));

  function validateStep(): boolean {
    setErrors({});
    if (current === "Role") {
      if (!data.role) { toast.error("Select a role to continue"); return false; }
      return true;
    }
    if (current === "Personal") {
      const r = personalSchema.safeParse(data);
      if (!r.success) { setErrors(fieldErrors(r.error.issues)); return false; }
      return true;
    }
    if (current === "Professional") {
      const r = professionalSchema.safeParse({ ...data, yearsOfExperience: data.yearsOfExperience || undefined });
      if (!r.success) { setErrors(fieldErrors(r.error.issues)); return false; }
      return true;
    }
    return true;
  }

  const next = () => validateStep() && setStep((s) => Math.min(s + 1, steps.length - 1));
  const back = () => setStep((s) => Math.max(s - 1, 0));

  async function enroll() {
    setLoading(true);
    try {
      const payload: RegisterPayload = {
        role: data.role as Role, name: data.name, email: data.email,
        phone: data.phone || undefined, password: data.password,
        registrationNumber: data.registrationNumber || undefined,
        specialization: professional ? data.specialization : undefined,
        department: data.department || undefined,
        hospital: data.hospital || undefined,
        yearsOfExperience: data.yearsOfExperience ? Number(data.yearsOfExperience) : undefined,
        licenseExpiry: data.licenseExpiry || undefined,
      };
      const user = await registerUser(payload);
      toast.success("Identity enrolled on-chain");
      router.replace("/dashboard");
      return user;
    } catch (e) {
      toast.error((e as ApiError).message ?? "Enrollment failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="w-full">
      {/* stepper */}
      <div className="mb-8 flex items-center justify-center gap-2 sm:gap-4">
        {steps.map((label, i) => (
          <div key={label} className="flex items-center gap-2 sm:gap-4">
            <div className="flex flex-col items-center gap-1.5">
              <div
                className={cn(
                  "grid h-10 w-10 place-items-center rounded-xl border text-sm font-semibold transition-all",
                  i === step && "border-transparent bg-primary text-primary-foreground shadow-glow",
                  i < step && "border-transparent bg-primary/15 text-primary",
                  i > step && "bg-muted text-muted-foreground",
                )}
              >
                {i < step ? <Check className="h-4 w-4" /> : i + 1}
              </div>
              <span className={cn("text-[10px] font-semibold uppercase tracking-wide",
                i === step ? "text-primary" : "text-muted-foreground")}>{label}</span>
            </div>
            {i < steps.length - 1 && <div className="h-px w-6 bg-border sm:w-10" />}
          </div>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-[1.15fr_.85fr]">
        <div className="rounded-2xl border bg-card p-6 shadow-card sm:p-8">
          <AnimatePresence mode="wait">
            <motion.div
              key={current}
              initial={{ opacity: 0, x: 16 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -16 }}
              transition={{ duration: 0.25 }}
            >
              {current === "Role" && <RoleStep data={data} onPick={(r) => setData((d) => ({ ...d, role: r }))} />}
              {current === "Personal" && <PersonalStep data={data} set={set} errors={errors} />}
              {current === "Professional" && <ProfessionalStep data={data} set={set} errors={errors} />}
              {current === "Review" && <ReviewStep data={data} professional={professional} />}
              {current === "Enroll" && <EnrollStep />}
            </motion.div>
          </AnimatePresence>

          <div className="mt-8 flex items-center justify-between">
            {step > 0 ? (
              <Button variant="ghost" onClick={back} disabled={loading}>
                <ArrowLeft className="h-4 w-4" /> Back
              </Button>
            ) : (
              <span className="text-sm text-muted-foreground">
                Have an account?{" "}
                <Link href="/login" className="font-semibold text-primary hover:underline">Sign in</Link>
              </span>
            )}
            {current === "Enroll" ? (
              <Button onClick={enroll} disabled={loading} size="lg">
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Boxes className="h-4 w-4" />}
                Enroll &amp; create identity
              </Button>
            ) : (
              <Button onClick={next} disabled={current === "Role" && !data.role}>
                Next step <ArrowRight className="h-4 w-4" />
              </Button>
            )}
          </div>
        </div>

        <AttributePreview role={data.role} name={data.name} organization={data.hospital} specialization={data.specialization} />
      </div>
    </div>
  );
}

/* ---------- steps ---------- */
function RoleStep({ data, onPick }: { data: WizardData; onPick: (r: Role) => void }) {
  return (
    <div>
      <h2 className="text-xl font-bold">Choose your system role</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        Your role determines the attributes and access rights encoded in your on-chain identity.
      </p>
      <div className="mt-5 grid gap-3 sm:grid-cols-2">
        {ROLE_DEFS.map((r) => {
          const Icon = ICONS[r.icon] ?? User;
          const selected = data.role === r.value;
          return (
            <button
              key={r.value}
              type="button"
              onClick={() => onPick(r.value)}
              className={cn(
                "group relative rounded-xl border p-4 text-left transition-all",
                selected ? "border-primary shadow-glow" : "hover:border-primary/40",
              )}
            >
              <span
                className={cn("absolute right-3 top-3 h-4 w-4 rounded-full border-2",
                  selected ? "border-primary bg-primary" : "border-muted-foreground/30")}
              />
              <span className="mb-2.5 grid h-10 w-10 place-items-center rounded-lg bg-accent text-accent-foreground">
                <Icon className="h-5 w-5" />
              </span>
              <p className="font-semibold">{r.label}</p>
              <p className="mt-0.5 text-xs leading-relaxed text-muted-foreground">{r.description}</p>
            </button>
          );
        })}
      </div>
    </div>
  );
}

function Field({ label, error, children }: { label: string; error?: string; children: React.ReactNode }) {
  return (
    <div className="space-y-1.5">
      <Label>{label}</Label>
      {children}
      {error && <p className="text-xs text-destructive">{error}</p>}
    </div>
  );
}

type SetFn = (k: keyof WizardData) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => void;

function PersonalStep({ data, set, errors }: { data: WizardData; set: SetFn; errors: Record<string, string> }) {
  return (
    <div>
      <h2 className="text-xl font-bold">Personal information</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        These identity attributes are hashed into your enrollment certificate.
      </p>
      <div className="mt-5 grid gap-4 sm:grid-cols-2">
        <Field label="Full name" error={errors.name}>
          <Input value={data.name} onChange={set("name")} placeholder="Dr. Rita Sharma" />
        </Field>
        <Field label="Email address" error={errors.email}>
          <Input type="email" value={data.email} onChange={set("email")} placeholder="rita@hospital.org" />
        </Field>
        <Field label="Phone number">
          <Input value={data.phone} onChange={set("phone")} placeholder="+91 98765 43210" />
        </Field>
        <div />
        <Field label="Create password" error={errors.password}>
          <Input type="password" value={data.password} onChange={set("password")} placeholder="••••••••" />
        </Field>
        <Field label="Confirm password" error={errors.confirmPassword}>
          <Input type="password" value={data.confirmPassword} onChange={set("confirmPassword")} placeholder="••••••••" />
        </Field>
      </div>
    </div>
  );
}

const selectCls =
  "flex h-11 w-full rounded-lg border border-input bg-background px-3.5 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

function ProfessionalStep({ data, set, errors }: { data: WizardData; set: SetFn; errors: Record<string, string> }) {
  return (
    <div>
      <h2 className="text-xl font-bold">Professional information</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        Credential attributes verified by your organization’s authority.
      </p>
      <div className="mt-5 grid gap-4 sm:grid-cols-2">
        <Field label="Medical registration number" error={errors.registrationNumber}>
          <Input value={data.registrationNumber} onChange={set("registrationNumber")} placeholder="MC-764378" />
        </Field>
        <Field label="Specialization">
          <select className={selectCls} value={data.specialization} onChange={set("specialization")}>
            {SPECIALIZATIONS.map((s) => <option key={s}>{s}</option>)}
          </select>
        </Field>
        <Field label="Department">
          <Input value={data.department} onChange={set("department")} placeholder="Cardiology" />
        </Field>
        <Field label="Hospital / organization" error={errors.hospital}>
          <Input value={data.hospital} onChange={set("hospital")} placeholder="Fortis Hospital" />
        </Field>
        <Field label="Years of experience">
          <Input type="number" min={0} value={data.yearsOfExperience} onChange={set("yearsOfExperience")} placeholder="10" />
        </Field>
        <Field label="License expiry date">
          <Input type="date" value={data.licenseExpiry} onChange={set("licenseExpiry")} />
        </Field>
      </div>
    </div>
  );
}

function ReviewStep({ data, professional }: { data: WizardData; professional: boolean }) {
  const rows: [string, string][] = [
    ["Role", ROLE_DEFS.find((r) => r.value === data.role)?.label ?? "—"],
    ["Full name", data.name], ["Email", data.email], ["Phone", data.phone],
    ["Registration #", data.registrationNumber],
    ["Specialization", professional ? data.specialization : "—"],
    ["Department", data.department], ["Organization", data.hospital],
    ["Experience", data.yearsOfExperience ? `${data.yearsOfExperience} yrs` : ""],
  ];
  return (
    <div>
      <h2 className="text-xl font-bold">Review your details</h2>
      <p className="mt-1 text-sm text-muted-foreground">Confirm before committing to the ledger.</p>
      <dl className="mt-5 divide-y rounded-xl border">
        {rows.filter(([, v]) => v).map(([k, v]) => (
          <div key={k} className="flex items-center justify-between px-4 py-3 text-sm">
            <dt className="text-muted-foreground">{k}</dt>
            <dd className="font-medium">{v}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function EnrollStep() {
  return (
    <div className="text-center">
      <div className="mx-auto grid h-16 w-16 place-items-center rounded-2xl bg-primary/10 text-primary">
        <Boxes className="h-8 w-8" />
      </div>
      <h2 className="mt-4 text-xl font-bold">Enroll on the blockchain</h2>
      <p className="mx-auto mt-1 max-w-sm text-sm text-muted-foreground">
        Your attributes will be written to the permissioned ledger and your access keys issued.
        This creates your immutable on-chain identity.
      </p>
    </div>
  );
}

/* ---------- helpers ---------- */
function fieldErrors(issues: { path: (string | number)[]; message: string }[]) {
  const out: Record<string, string> = {};
  for (const i of issues) {
    const key = String(i.path[0] ?? "");
    if (key && !out[key]) out[key] = i.message;
  }
  return out;
}
