# MedLedger — Blockchain EHR Frontend

Production-grade **Next.js 15 / React 19 / TypeScript** frontend for a hybrid
blockchain-based Electronic Health Record platform. It consumes a FastAPI
backend over REST only — no blockchain / encryption / IPFS logic lives here.

## Stack
Next.js 15 (App Router) · React 19 · TypeScript · Tailwind CSS · shadcn/ui ·
Framer Motion · Lucide · TanStack Query · Axios · React Hook Form · Zod · Recharts.

## Prerequisites
- **Node.js ≥ 18.18** (Node 20 LTS recommended) and npm.
  Check: `node -v && npm -v`. Install from https://nodejs.org or via `nvm`.

## Run it (localhost)
```bash
cd ehr-frontend
cp .env.example .env.local          # then set NEXT_PUBLIC_API_URL to your FastAPI URL
npm install                         # postinstall auto-applies the WASM-SWC fix below
npm run dev                         # http://localhost:3000
```
Build for production: `npm run build && npm start`.

### Note: SWC compiler on this machine
The prebuilt **native SWC** binaries crash (`SIGBUS`) on this VM (Ubuntu 26.04 /
kernel 7.0 — glibc newer than the shipped binary). The project therefore runs on
the **pure-WASM SWC** compiler: `@next/swc-wasm-nodejs` is a dependency and a
`postinstall` script (`scripts/use-wasm-swc.mjs`) removes the crashing
`@next/swc-linux-x64-*` packages after every install. This is automatic — you
don't need to do anything. `npm run dev` compiles pages on demand (a few seconds
each on WASM); a full `npm run build` also works but is slower under WASM.

## Connect your backend
All endpoints live in **one file** — [`src/lib/api/endpoints.ts`](src/lib/api/endpoints.ts).
Point `NEXT_PUBLIC_API_URL` at your FastAPI base URL and adjust the paths to match
your routes. Auth uses JWT with automatic refresh (`src/lib/api/http.ts`):
a `401` triggers a single `POST /auth/refresh`, then the request is replayed.

> Tip: paste your `/openapi.json` and the types in `src/types/api.ts` + the
> endpoint paths can be aligned exactly to your schema.

## Project structure (feature-based)
```
src/
  app/                 # App Router routes + root layout/providers
  components/
    ui/                # shadcn primitives (button, card, …)
    shared/            # cross-feature components (cards, tables, charts…)
  features/            # auth, dashboard, records, access, audit,
                       #   blockchain, profile, settings  (self-contained)
  lib/
    api/
      http.ts          # Axios instance: JWT attach + refresh + error normalize
      endpoints.ts     # single source of truth for all backend paths
      services/        # typed service per domain (auth, records, access, …)
    auth/              # token storage + auth helpers
    utils.ts           # cn(), formatters
  config/site.ts       # nav + role config
  types/api.ts         # shared domain types (mirror your API models)
  hooks/               # shared hooks
```

## Design system
Original "enterprise healthcare" theme (calm teal primary, slate neutrals) via
CSS variables in `src/app/globals.css`, light + dark mode (`next-themes`).

## Adding shadcn components
```bash
npx shadcn@latest add dialog dropdown-menu avatar input label tabs badge table
```
`components.json` is already configured (New York style, teal base).
