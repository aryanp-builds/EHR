# Presentation Guide — Where Everything Is & How to Show It

Quick map for demos. **If sir asks for a part, find the row and run/open what's
listed.** Paths are from the project root `~/EHR`.

---

## 0. Launch the live system (one command)

```bash
# terminal 1 — IPFS
ipfs daemon

# terminal 2 — full real stack (Fabric + OpenABE + Ursa + IPFS)
cd ~/EHR && bash start-dev.sh --full        # API :8000 + web app :3000
#   (fast local mode for quick UI:  bash start-dev.sh)
```
Web app → **http://localhost:3000** · logins: `patient@ehr.io/patient`,
`doctor@ehr.io/doctor`, `admin@ehr.io/admin`.

Backend CLI demo (no UI), shows the whole Fig-6 flow on screen:
```bash
cd ~/EHR/ehr-system && source .venv/bin/activate
python -m ehr.app.workflow demo          # encrypt → IPFS → ledger → consent → decrypt
python -m ehr.app.workflow broadcast     # BGW broadcast to a care-team
```

---

## 1. Reports (all in `docs/reports/`)

| If sir asks for… | File |
|---|---|
| Functional test report | `docs/reports/LEDGER-TEST-REPORT.docx` |
| Performance test report (IEEE-style) | `docs/reports/LEDGER-PERFORMANCE-TEST-REPORT.docx` |
| Broadcast vs Ring-LWE comparison report | `docs/reports/TASK3-BROADCAST-VS-RINGLWE-REPORT.docx` |
| Whole-project report (short, with charts) | `docs/reports/MedLedger-Report.pdf` |
| Performance results only (tables + charts) | `docs/reports/MedLedger-Performance-Results.pdf` |
| Full documentation (legacy, 23 pages) | `docs/reports/MedLedger-Documentation.pdf` |

Regenerate any of these:
```bash
cd ~/EHR/ehr-system && source .venv/bin/activate
python -m benchmarks.make_report_pdf        # MedLedger-Report.pdf
python -m benchmarks.make_perf_pdf          # MedLedger-Performance-Results.pdf
python -m benchmarks.make_task3_report      # TASK3 comparison report
```

---

## 2. Cryptography (the security layer)

| If sir asks for… | Code | How to show it |
|---|---|---|
| Attribute-based encryption (MA-ABE / CP-ABE) | `ehr-system/ehr/abe/` | run demo; or `python -m benchmarks.bench maabe` |
| Anonymous signatures (ABSA) | `ehr-system/ehr/absa/` | `python -m benchmarks.bench absa` |
| Homomorphic encryption (Paillier) | `ehr-system/ehr/paillier/he.py` | `python -m benchmarks.bench paillier` |
| Broadcast encryption (BGW) | `ehr-system/ehr/broadcast/bgw.py` | `python -m ehr.app.workflow broadcast` |
| Post-quantum (Ring-LWE) | `ehr-system/ehr/lattice/ringlwe.py` | `python -m benchmarks.broadcast_vs_ringlwe` |
| Which encryption is used & why | `docs/ENCRYPTION.md` | open |
| Concepts explained simply | `docs/CONCEPTS.md` | open |

---

## 3. Blockchain (Hyperledger Fabric)

| If sir asks for… | Location | How to show it |
|---|---|---|
| The smart contract (chaincode) | `ehr-system/chaincode/ehr/ehr.go` | open |
| Fabric driver (Python ↔ Fabric) | `ehr-system/ehr/fabric/` | open |
| Bring the network up | `ehr-system/scripts/finish_fabric.sh` | `bash scripts/finish_fabric.sh` |
| Query the ledger live | — | `source scripts/fabric_env.sh org1 && peer chaincode query -C mychannel -n ehr -c '{"function":"GetAccessLog","Args":["*"]}'` |
| Blockchain explorer (in the app) | admin login → **Blockchain** page | shows real block numbers + hashes |
| Running containers | — | `docker ps` (orderer + 2 peers + 2 chaincode) |

---

## 4. IPFS off-chain storage

| If sir asks for… | Location | How to show it |
|---|---|---|
| IPFS storage code | `ehr-system/ehr/storage/ipfs.py` | open |
| Proof a record is encrypted on IPFS | live evidence panel | `bash ehr-system/scripts/demo-evidence.sh` |
| Fetch an encrypted blob by CID | — | `ipfs cat <CID> \| xxd \| head` (random bytes) |

> Key point: the encrypted record lives on IPFS; only the **CID + policy + access
> log** are on-chain.

---

## 5. Access control, consent & admin

| If sir asks for… | Location |
|---|---|
| Consent gate (patient grants/revokes) | `chaincode/ehr/ehr.go` (`GrantConsent`/`RevokeConsent`) + `ehr/web/api.py` (`_decide`) |
| Only the patient can grant (not the doctor/admin) | `ehr/web/api.py` → `_decide` (patient-only) |
| Admin minimized to oversight-only | `ehr/web/api.py` → `can_view`, `_can_diagnose`, `records_for`, ROLES (admin `abe: []`) |

---

## 6. Performance & benchmarks

| If sir asks for… | Location | How to show it |
|---|---|---|
| Crypto primitive benchmarks | `ehr-system/benchmarks/bench.py` | `python -m benchmarks.bench all` |
| End-to-end latency/throughput | `ehr-system/benchmarks/api_bench.py` | `python -m benchmarks.api_bench` (API running) |
| Caliper load-sweep harness | `ehr-system/caliper/` | see `caliper/blocksize_sweep.sh` |
| Measured numbers + charts | `ehr-system/results/*.csv`, `*.png` | open, or the performance report |
| Metrics definitions (how measured) | `docs/METRICS.md` | open |

---

## 7. Comparison work (Task 3 & Task 5)

| If sir asks for… | Location |
|---|---|
| Broadcast vs Ring-LWE (done) | `docs/BROADCAST-VS-RINGLWE.md` + `docs/reports/TASK3-...docx` + `ehr-system/benchmarks/broadcast_vs_ringlwe.py` |
| MedRec / MeDShare / MedChain baselines (planned) | plan in chat; will live in `ehr-system/baselines/` |

---

## 8. Frontend & docs

| If sir asks for… | Location | How to show it |
|---|---|---|
| Web app (Next.js) | `ehr-frontend/` | `bash start-dev.sh` → http://localhost:3000 |
| Architecture / overview | `docs/README.md` | open |
| Install / setup guide | `docs/INSTALLATION.md` | open |
| Demo run-book & video script | `docs/DEMO-RUNBOOK.md`, `docs/DEMO-VIDEO.md` | open |

---

## 9. One-look project map

```
~/EHR/
├── PRESENTATION-GUIDE.md      ← THIS FILE
├── start-dev.sh               ← launch everything
├── docs/
│   ├── reports/               ← ALL reports (.docx / .pdf)
│   └── *.md                   ← technical docs & guides
├── ehr-system/                ← BACKEND
│   ├── ehr/{abe,absa,paillier,broadcast,lattice}/   ← cryptography
│   ├── ehr/storage/ipfs.py    ← IPFS
│   ├── ehr/fabric/            ← blockchain driver
│   ├── chaincode/ehr/ehr.go   ← smart contract
│   ├── benchmarks/            ← performance tests + report generators
│   ├── caliper/               ← load-test harness
│   └── scripts/               ← setup + demo scripts
└── ehr-frontend/              ← FRONTEND (Next.js)
```
