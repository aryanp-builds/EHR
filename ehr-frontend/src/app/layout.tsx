import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "./providers";

export const metadata: Metadata = {
  title: {
    default: "MedLedger — Blockchain EHR Platform",
    template: "%s · MedLedger",
  },
  description:
    "Hybrid blockchain-based Electronic Health Record management — attribute-based access control, IPFS storage, and immutable audit trails.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="min-h-screen bg-background font-sans">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
