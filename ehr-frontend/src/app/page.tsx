import Link from "next/link";
import { ArrowRight, ShieldCheck, Boxes, FileLock2, Activity } from "lucide-react";
import { Button } from "@/components/ui/button";
import { siteConfig } from "@/config/site";

const features = [
  { icon: ShieldCheck, title: "Attribute-based access", body: "Consent-driven, policy-enforced access decisions recorded on-chain." },
  { icon: FileLock2, title: "Encrypted at rest", body: "Records encrypted before leaving the client, stored off-chain on IPFS." },
  { icon: Boxes, title: "Immutable ledger", body: "Every upload and access event is a verifiable blockchain transaction." },
  { icon: Activity, title: "Full audit trail", body: "Real-time, tamper-evident logs for compliance and traceability." },
];

export default function LandingPage() {
  return (
    <main className="relative min-h-screen overflow-hidden">
      <div className="grid-bg pointer-events-none absolute inset-0 opacity-60" />
      <div className="absolute -top-40 left-1/2 h-96 w-[42rem] -translate-x-1/2 rounded-full bg-primary/20 blur-3xl" />

      <header className="relative z-10 mx-auto flex max-w-6xl items-center justify-between px-6 py-6">
        <div className="flex items-center gap-2.5">
          <div className="grid h-10 w-10 place-items-center rounded-xl bg-primary text-primary-foreground shadow-glow">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div className="leading-tight">
            <p className="text-[15px] font-bold">{siteConfig.name}</p>
            <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-muted-foreground">
              {siteConfig.tagline}
            </p>
          </div>
        </div>
        <nav className="flex items-center gap-3">
          <Button asChild variant="ghost">
            <Link href="/login">Sign in</Link>
          </Button>
          <Button asChild>
            <Link href="/register">Get started</Link>
          </Button>
        </nav>
      </header>

      <section className="relative z-10 mx-auto max-w-3xl px-6 pb-16 pt-20 text-center">
        <span className="inline-flex items-center gap-2 rounded-full border bg-card/70 px-3 py-1 text-xs font-medium text-muted-foreground backdrop-blur">
          <span className="h-1.5 w-1.5 rounded-full bg-success" /> Permissioned blockchain · HIPAA-minded
        </span>
        <h1 className="mt-6 text-balance text-5xl font-extrabold tracking-tight sm:text-6xl">
          Health records, <span className="text-primary">secured by the ledger.</span>
        </h1>
        <p className="mx-auto mt-5 max-w-xl text-pretty text-lg text-muted-foreground">
          A hybrid blockchain platform for storing, sharing, and auditing electronic health records —
          with encryption, IPFS storage, and patient-controlled access.
        </p>
        <div className="mt-8 flex items-center justify-center gap-3">
          <Button asChild size="lg">
            <Link href="/register">
              Create your identity <ArrowRight className="h-4 w-4" />
            </Link>
          </Button>
          <Button asChild size="lg" variant="outline">
            <Link href="/login">Sign in</Link>
          </Button>
        </div>
      </section>

      <section className="relative z-10 mx-auto grid max-w-5xl gap-4 px-6 pb-24 sm:grid-cols-2 lg:grid-cols-4">
        {features.map((f) => (
          <div key={f.title} className="glass rounded-xl border p-5 shadow-soft">
            <div className="mb-3 grid h-10 w-10 place-items-center rounded-lg bg-accent text-accent-foreground">
              <f.icon className="h-5 w-5" />
            </div>
            <h3 className="text-sm font-semibold">{f.title}</h3>
            <p className="mt-1 text-sm text-muted-foreground">{f.body}</p>
          </div>
        ))}
      </section>
    </main>
  );
}
