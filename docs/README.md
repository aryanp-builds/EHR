# MedLedger — Hybrid Blockchain-Based EHR Management System

A full-stack, blockchain-based Electronic Health Record (EHR) platform that lets
patients own and encrypt their medical records, store them off-chain on IPFS,
anchor their metadata on a permissioned ledger, and grant doctors **consent-based**
access — with an immutable audit trail and a doctor-side AI-analysis /
diagnosis-report cycle.

The cryptographic and architectural design follows:

> H. Guo, W. Li, M. Nejad, C.-C. Shen, **"A Hybrid Blockchain-Edge Architecture
> for Electronic Health Record Management With Attribute-Based Cryptographic
> Mechanisms,"** *IEEE Transactions on Network and Service Management*, vol. 20,
> no. 2, pp. 1759–1774, June 2023,

and the data-access workflow of the *Illustrative Example* (18-step
Patient ↔ Doctor flow: register → encrypt → IPFS/CID → blockchain → request →
grant → decrypt → AI analysis → diagnosis report → patient reads).

> 📚 **This folder contains four documents:**
> - **[README.md](README.md)** — this overview: architecture, structure, config, execution.
> - **[INSTALLATION.md](INSTALLATION.md)** — detailed, step-by-step install & setup.
> - **[ENCRYPTION.md](ENCRYPTION.md)** — encryption techniques used, incl. broadcast encryption, with rationale.
> - **[PERFORMANCE.md](PERFORMANCE.md)** — measured evaluation (upload, storage, blockchain, access control).

---

## 1. What the system does

| Actor | Capabilities |
|---|---|
| **Patient** (data owner) | Register a blockchain identity; upload medical records (encrypted → IPFS → on-chain); grant / revoke each doctor's consent; read diagnosis reports; view their own record history. |
| **Doctor / Nurse / Lab** | Search patients; request access to a record; once granted, decrypt & view; run an AI analysis and publish an encrypted **diagnosis report** back to the patient. |
| **Administrator** | Oversight only: system-wide **audit log**, **blockchain explorer**, users & network health. |

Every upload, access request, grant/deny/revoke, and diagnosis is recorded as an
**immutable transaction** on the ledger; access is **completely consent-based**
(no attribute set or ACL rule can override the patient's decision).

---

## 2. Two-tier architecture

```
┌───────────────────────────┐         REST / JSON (JWT + CORS)        ┌────────────────────────────────┐
│   FRONTEND  (ehr-frontend) │  ───────────────────────────────────▶  │   BACKEND  (ehr-system)          │
│   Next.js 15 · React 19    │                                         │   Python · real cryptography      │
│   TypeScript · Tailwind    │  ◀───────────────────────────────────  │                                  │
│   TanStack Query · Axios   │                                         │   ehr/web/api.py  (Flask API)     │
└───────────────────────────┘                                         │        │                          │
   http://localhost:3000                                              │        ▼                          │
                                                                      │   EHRSystem  (ehr/app/system.py)  │
                                                                      │    ├── MA-ABE encryption           │
                                                                      │    ├── ABSA authentication         │
                                                                      │    ├── Paillier HE                 │
                                                                      │    ├── BGW broadcast encryption    │
                                                                      │    ├── IPFS off-chain storage      │
                                                                      │    └── hash-chained ledger / Fabric│
                                                                      └────────────────────────────────┘
                                                                             http://localhost:8000
```

- **Frontend** (`ehr-frontend/`) — a production-grade Next.js app. It renders the
  role dashboards and consumes the REST API only; it holds **no** crypto/ledger logic.
- **Backend** (`ehr-system/`) — the cryptographic engine (ABSA, MA-ABE, Paillier,
  BGW), IPFS storage, and the ledger. `ehr/web/api.py` exposes it over REST.

Sensitive EHR bytes are **never on-chain**: only the encrypted blob's IPFS CID and
the access-control log are recorded on the ledger.

---

## 3. Project structure

```
EHR/
├── docs/                         ← THIS documentation folder
│   ├── README.md                 (overview — this file)
│   ├── INSTALLATION.md           (detailed setup guide)
│   ├── ENCRYPTION.md             (encryption techniques + rationale)
│   └── PERFORMANCE.md            (measured evaluation)
│
├── ehr-system/                   ← BACKEND (Python)
│   ├── ehr/
│   │   ├── absa/                 Attribute-Based Signature Aggregation (Ursa + py_ecc)
│   │   ├── abe/                  Multi-Authority CP-ABE (OpenABE + py_ecc), LSSS, KEM/DEM
│   │   ├── paillier/             Paillier homomorphic encryption
│   │   ├── broadcast/            BGW broadcast encryption
│   │   ├── storage/              IPFS client + one-time URL service
│   │   ├── fabric/               ledger model, local hash-chain, Fabric driver
│   │   ├── app/                  EHRSystem orchestration + CLI workflow
│   │   ├── common/               BLS12-381 primitives
│   │   └── web/api.py            REST API bridge  ← the frontend talks to this
│   ├── chaincode/ehr/ehr.go      Hyperledger Fabric smart contract (Go)
│   ├── benchmarks/               bench.py (crypto), api_bench.py (end-to-end)
│   ├── scripts/                  setup_fabric.sh, setup_ursa.sh, setup_openabe.sh …
│   ├── tests/                    pytest suite (69 tests)
│   ├── results/                  benchmark CSVs + PNG charts
│   └── docs/DESIGN.md            cryptographic design & paper mapping
│
├── ehr-frontend/                 ← FRONTEND (Next.js 15 / TypeScript)
│   ├── src/
│   │   ├── app/                  App Router routes (auth group + protected app group)
│   │   ├── components/ui|shared|layout   design system + reusable components
│   │   ├── features/             auth, dashboard, records, access, audit,
│   │   │                          blockchain, profile, settings, directory
│   │   ├── lib/api/              Axios client, endpoints map, typed services
│   │   ├── config/ types/ hooks/
│   ├── tailwind.config.ts · package.json · README.md
│
├── start-dev.sh                  ← one command to launch BOTH servers
└── 2. A Hybrid Blockchain-Edge …pdf   base research paper
```

---

## 4. Prerequisites

| Component | Requirement | Used for |
|---|---|---|
| **Python** | ≥ 3.11 (tested on 3.14) | backend crypto + REST API |
| **Node.js** | ≥ 18.18 (20 LTS recommended) | frontend |
| **npm** | bundled with Node | frontend deps |
| Docker + Compose *(optional)* | for the **real Hyperledger Fabric** ledger | otherwise a built-in hash-chained ledger is used |
| kubo / IPFS *(optional)* | for a **real IPFS** node | otherwise a local content-addressed fallback is used |
| Rust, OpenABE toolchain *(optional)* | for the **exact paper crypto stack** (Ursa + OpenABE) | otherwise faithful pure-Python backends are used (default) |

**The system runs end-to-end with just Python + Node** — Docker/IPFS/Rust are only
needed to swap in the "real" production components. See **INSTALLATION.md**.

---

## 5. Configuration

| Where | Setting | Default |
|---|---|---|
| `ehr-frontend/.env.local` | `NEXT_PUBLIC_API_URL` | `http://localhost:8000` (the backend REST API) |
| `ehr-frontend/.env.local` | `NEXT_PUBLIC_IPFS_GATEWAY` | `https://ipfs.io/ipfs` (optional preview gateway) |
| backend (env) | `PORT` | `8000` (REST API port) |
| backend (env) | `CORS_ORIGIN` | `*` (set to `http://localhost:3000` to lock down) |
| backend (env) | `EHR_SECRET` | random per run (set a fixed value to keep tokens valid across restarts) |

All backend endpoint paths live in **one file** on the frontend —
`ehr-frontend/src/lib/api/endpoints.ts` — so aligning to a different API only
means editing that file.

---

## 6. Execution

### Fastest path — one command (both servers)
```bash
cd ~/EHR
bash start-dev.sh
```
- API  → http://localhost:8000
- App  → http://localhost:3000

### Or start each manually
```bash
# 1) Backend REST API
cd ~/EHR/ehr-system
python3 -m venv .venv && source .venv/bin/activate
pip install -e . flask
python -m ehr.web.api                 # http://localhost:8000

# 2) Frontend (new terminal)
cd ~/EHR/ehr-frontend
npm install
npm run dev                            # http://localhost:3000
```

### Demo accounts (password = the word)
| Email | Password | Role |
|---|---|---|
| `patient@ehr.io` | `patient` | Patient |
| `doctor@ehr.io` | `doctor` | Doctor |
| `admin@ehr.io` | `admin` | Administrator |

…or register a new identity in the UI (Role → Personal → Professional → Review → Enroll).

### End-to-end demo flow
1. **Doctor** signs in → searches *"annie"* → **Request access** to a record.
2. **Patient** signs in → **Access Requests** → **Grant** (consent + on-chain tx).
3. **Doctor** opens the record → **Add diagnosis** → **Run AI analysis** → **Encrypt & publish**.
4. **Patient** opens the record → reads the diagnosis under **Diagnosis reports**.
5. **Admin** signs in → **Audit Logs** + **Blockchain** (admin-only oversight).

### The CLI backend (no frontend)
```bash
cd ~/EHR/ehr-system && source .venv/bin/activate
python -m ehr.app.workflow demo        # Fig.6 workflow: encrypt→IPFS→ledger→ABSA→consent→decrypt
python -m ehr.app.workflow broadcast   # BGW broadcast to a revocable care team
pytest                                 # 69-test suite
```

---

## 7. Verification & evaluation

```bash
cd ~/EHR/ehr-system && source .venv/bin/activate
python -m benchmarks.bench all         # crypto primitive benchmarks → results/*.csv + charts
python -m benchmarks.api_bench         # end-to-end latency/throughput (API must be running)
```
Measured results and the comparison to the base paper are in **PERFORMANCE.md**.

---

## 8. Security model (summary)

- **Confidentiality** — records are MA-ABE encrypted (KEM/DEM hybrid); the ledger
  stores only the CID. Content is served **access-gated** by the backend
  (`/records/{id}/content` → `200` for authorized viewers, `403` otherwise).
- **Consent** — a request is authorized only if the patient holds an active,
  revocable `Consent` for `(record, requester, operation)`; no attribute or ACL
  rule overrides it.
- **Authentication** — ABSA proves attribute ownership anonymously with a `(t,n)`
  threshold; JWT bearer tokens (with refresh) secure the REST layer.
- **Integrity / auditability** — every action is an immutable ledger transaction;
  the audit log is hash-chain verified and **admin-only** (patients/doctors see
  only events involving them).

> ⚠️ This is a **reference / educational** implementation — the constructions are
> correct and functional but not hardened for production (see ENCRYPTION.md §7).
