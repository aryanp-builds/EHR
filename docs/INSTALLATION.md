# Installation & Setup Guide

This guide takes you from a clean machine to a running MedLedger system. There
are two tiers:

- **Tier A — Default (recommended):** Python + Node only. Real cryptography
  (MA-ABE, ABSA, Paillier, BGW) runs in pure Python; a built-in hash-chained
  ledger and a local content-addressed store stand in for Fabric/IPFS. **Nothing
  else to install.** This is what runs the full UI and all demos.
- **Tier B — Exact paper stack (optional):** swap in real **Hyperledger Fabric**,
  **kubo/IPFS**, **Hyperledger Ursa** (ABSA), and **OpenABE** (MA-ABE).

Follow Tier A first; add Tier B components only if you need them.

---

## 0. System requirements

| | Minimum | Recommended |
|---|---|---|
| OS | Linux / macOS / WSL2 | Ubuntu 22.04+ |
| Python | 3.11 | 3.11–3.14 |
| Node.js | 18.18 | 20 LTS |
| RAM | 4 GB | 8 GB (16 GB if building Fabric) |
| Disk | 2 GB | 5 GB |

Check what you have:
```bash
python3 --version      # ≥ 3.11
node -v                # ≥ 18.18
npm -v
```

---

## Tier A — Default setup (Python + Node)

### A.1 Get the project
```bash
cd ~
# the project lives in ~/EHR with two sub-projects: ehr-system (backend) and ehr-frontend
ls EHR      # ehr-system  ehr-frontend  docs  start-dev.sh
```

### A.2 Backend (REST API + cryptography)
```bash
cd ~/EHR/ehr-system

python3 -m venv .venv
source .venv/bin/activate

pip install --upgrade pip
pip install -e .          # installs py_ecc, phe, click, requests
pip install flask         # REST API server

# sanity check — run the test suite (pure-Python crypto, ~1 min)
pytest -q                 # expect: all tests pass
```

Start the API:
```bash
python -m ehr.web.api     # serves http://127.0.0.1:8000
# leave this running
```
Verify in another terminal:
```bash
curl -s http://127.0.0.1:8000/blockchain/health
# {"status":"healthy","peers":3,"blockHeight":…,"chaincode":"ehr-access-control",…}
```

### A.3 Frontend (Next.js)
```bash
cd ~/EHR/ehr-frontend

# point the app at the backend (already set by default)
cp .env.example .env.local      # NEXT_PUBLIC_API_URL=http://localhost:8000

npm install                     # installs all deps (a few minutes)
npm run dev                     # serves http://localhost:3000
```
Open **http://localhost:3000** and sign in with `doctor@ehr.io / doctor`.

### A.4 One-command launch (both together)
Instead of two terminals:
```bash
cd ~/EHR
bash start-dev.sh               # starts API (:8000) and frontend (:3000); Ctrl+C stops both
```

That's it — the full system is running on Tier A.

---

## Tier B — Real production components (optional)

Each is independent; add only what you need. The backend auto-detects them and
falls back gracefully when absent.

### B.1 Real IPFS (kubo)
```bash
# install kubo (see https://docs.ipfs.tech/install/command-line/)
ipfs init
ipfs daemon                     # runs the local IPFS API on :5001
```
The storage layer uses the local node automatically when it's reachable;
otherwise it uses a deterministic local content-addressed fallback.

### B.2 Real Hyperledger Fabric ledger
Requires **Docker** + the `docker compose` plugin.
```bash
# grant your user Docker access (either the group, or a socket ACL that takes effect now)
sudo usermod -aG docker $USER            # then re-login, OR:
sudo setfacl -m u:$USER:rw /var/run/docker.sock

cd ~/EHR/ehr-system
bash scripts/finish_fabric.sh            # pulls images → mychannel → deploys ehr chaincode
source scripts/fabric_env.sh org1
python -m ehr.app.workflow demo --backend fabric --absa ursa
```
> **Docker-29 note:** the chaincode is deployed as **Chaincode-as-a-Service**
> (`deployCCAAS`), because fabric-peer 2.5's embedded Docker client is older than
> Docker 29's minimum API. This is handled by the script. See `ehr-system/README.md`.

**Run the whole UI on real Fabric.** The REST API selects its ledger from the
`LEDGER_BACKEND` env var, so the frontend can run against the live chaincode:
```bash
# after finish_fabric.sh has the network up:
cd ~/EHR
bash start-dev.sh --fabric               # API (:8000) on Fabric+Ursa · frontend (:3000)
```
Every upload becomes a `RegisterEHR` invoke, every consent grant/revoke a
`GrantConsent`/`RevokeConsent` invoke, and the admin **Blockchain** page shows the
**real Fabric block numbers and hashes**. (Equivalent manual form:
`source scripts/fabric_env.sh org1 && LEDGER_BACKEND=fabric ABSA_BACKEND=ursa python -m ehr.web.api`.)
Expect each write to take ~2–3 s — that is real endorsement + ordering, not a bug.

### B.3 Exact paper crypto stack (Ursa + OpenABE)
```bash
cd ~/EHR/ehr-system
bash scripts/setup_ursa.sh               # builds the Ursa BLS shim (needs Rust)
bash scripts/setup_openabe.sh            # builds OpenABE (patched for gcc-15)
python -m ehr.app.workflow demo --absa ursa --abe openabe
```
Both libraries are unmaintained; the scripts contain the exact patches needed to
build them on modern toolchains (Ubuntu 26.04 / gcc-15 / cmake-4 / OpenSSL-3).

---

## Running in VS Code

1. **Open the folder** `~/EHR/ehr-frontend` (or `~/EHR/ehr-system`).
2. Install the **Python** extension; `Ctrl+Shift+P` → *Python: Select Interpreter*
   → choose `.venv/bin/python` (a `.vscode/` config is already provided for the
   backend — `F5` runs the API / CLI demo).
3. For the frontend, open a terminal (`Ctrl+``) and run `npm run dev`.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| **Register/login → "Network error"** | Backend not running on :8000 | Start it: `python -m ehr.web.api` (or `start-dev.sh`). Check `curl localhost:8000/blockchain/health`. |
| **`ChunkLoadError` / page loads unstyled** | Stale Next.js dev build after heavy edits | `cd ehr-frontend && rm -rf .next && npm run dev`, then **hard-refresh** (`Ctrl+Shift+R`). |
| **`Address already in use` (:3000 or :8000)** | An old server is still running | `fuser -k 3000/tcp` / `fuser -k 8000/tcp`, or use another port: `PORT=8080 python -m ehr.web.api`. |
| **`Bus error (core dumped)` on `next build`** | Prebuilt native SWC crashes on very new glibc | Already handled: the project pins **WASM SWC** (`@next/swc-wasm-nodejs`) via a `postinstall` script. Use `npm run dev`. |
| **Report preview shows a 500 / IPFS gateway error** | Content is encrypted & on a local node, not public IPFS | Fixed in-app: preview now fetches via the access-gated backend endpoint. Hard-refresh. |
| **Uploaded records vanish after a restart** | Backend state is **in-memory** | Expected for the demo. Set a fixed `EHR_SECRET` to keep tokens valid; ask for the optional SQLite persistence to keep data. |
| **`pytest` import errors** | venv not activated | `source .venv/bin/activate` inside `ehr-system`. |

---

## Uninstall / reset

```bash
# stop servers
fuser -k 3000/tcp 8000/tcp 2>/dev/null

# frontend clean build
cd ~/EHR/ehr-frontend && rm -rf .next node_modules

# backend venv
cd ~/EHR/ehr-system && rm -rf .venv

# (Tier B) tear down Fabric
cd ~/EHR/ehr-system/.tools/fabric-samples/test-network && ./network.sh down
```
