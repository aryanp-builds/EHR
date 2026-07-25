import Link from "next/link";
import { ShieldCheck } from "lucide-react";
import { siteConfig } from "@/config/site";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="relative min-h-screen">
      <div className="grid-bg pointer-events-none absolute inset-0 opacity-50" />
      <div className="absolute -top-32 left-1/2 h-80 w-[36rem] -translate-x-1/2 rounded-full bg-primary/15 blur-3xl" />
      <div className="relative z-10 mx-auto flex min-h-screen max-w-6xl flex-col px-6">
        <header className="flex items-center gap-2.5 py-6">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-primary text-primary-foreground shadow-glow">
              <ShieldCheck className="h-5 w-5" />
            </span>
            <span className="text-[15px] font-bold">{siteConfig.name}</span>
          </Link>
        </header>
        <main className="flex flex-1 items-center justify-center py-8">{children}</main>
        <footer className="py-6 text-center text-xs text-muted-foreground">
          © {new Date().getFullYear()} {siteConfig.name} · Permissioned blockchain EHR
        </footer>
      </div>
    </div>
  );
}
