# Installation & Setup Guide

This guide takes you from a clean machine to a running MedLedger system on the
**full paper stack**: real **Hyperledger Fabric** (4 organizations, 8 peers, 1
orderer, Raft), real **kubo/IPFS** off-chain storage, real **Hyperledger Ursa**
(attribute-based signatures) and real **OpenABE** (multi-authority attribute-based
encryption). This is the exact architecture from the paper.

Once everything is built, the whole system starts with **one command**:

```bash
cd ~/EHR
bash start-dev.sh --full
```

---

## 0. System requirements

| | Minimum | Recommended |
|---|---|---|
| OS | Linux / WSL2 | Ubuntu 22.04+ |
| CPU | Dual-core x86-64 | Quad-core x86-64 (AVX2) |
| Python | 3.11 | 3.11–3.14 |
| Node.js | 18.18 | 20 LTS |
| Go | 1.20 | 1.22+ |
| Docker | 20+ with the `docker compose` plugin | latest |
| RAM | 8 GB | 16 GB |
| Disk | 10 GB | 20 GB (SSD) |

Check what you have:
```bash
python3 --version      # ≥ 3.11
node -v                # ≥ 18.18
go version             # ≥ 1.20
docker --version       # 20+
```

---

## 1. Get the project

```bash
cd ~
# the project lives in ~/EHR with two sub-projects plus docs and the launcher
ls EHR      # ehr-system  ehr-frontend  docs  start-dev.sh
```

---

## 2. Docker access (one-time)

Hyperledger Fabric runs in Docker, so your user needs Docker access:
```bash
sudo usermod -aG docker $USER            # then log out and back in, OR:
sudo setfacl -m u:$USER:rw /var/run/docker.sock   # takes effect immediately
```

---

## 3. Backend (Python REST API + cryptography)

```bash
cd ~/EHR/ehr-system

python3 -m venv .venv
source .venv/bin/activate

pip install --upgrade pip
pip install -e .          # installs py_ecc, phe, click, requests
pip install flask flask-cors
```

---

## 4. IPFS (kubo)

```bash
# install kubo (see https://docs.ipfs.tech/install/command-line/)
ipfs init                # one-time
```
The daemon is started automatically by `start-dev.sh --full`; you do not need to
start it by hand.

---

## 5. Build the exact paper cryptography (Ursa + OpenABE)

These two libraries are **required** — they are the real cryptography from the
paper. OpenABE provides the multi-authority attribute-based encryption; Ursa
provides the attribute-based signatures.

```bash
cd ~/EHR/ehr-system
bash scripts/setup_ursa.sh               # builds the Ursa BLS shim (needs Rust)
bash scripts/setup_openabe.sh            # builds OpenABE (patched for modern gcc)
```
Both libraries are unmaintained upstream; the scripts contain the exact patches
needed to build them on modern toolchains (gcc-15 / cmake-4 / OpenSSL-3).

---

## 6. Start the whole system (one command)

```bash
cd ~/EHR
bash start-dev.sh --full
```

`start-dev.sh --full` does everything for you:

1. starts the **IPFS** daemon (port 5001) if it isn't already running;
2. brings up the **4-org / 8-peer Fabric network** and creates channel `mychannel`;
3. deploys the **ehr chaincode** as a Chaincode-as-a-Service (majority endorsement);
4. starts the **REST API** on `:8000` with `LEDGER_BACKEND=fabric`, `ABSA_BACKEND=ursa`,
   `ABE_BACKEND=openabe`;
5. starts the **Next.js frontend** on `:3000`.

The first run takes a few minutes (it builds the Fabric network and chaincode).
Later runs reuse the running network and start in seconds. Press `Ctrl+C` to stop
the API and frontend.

---

## 7. Verify

In another terminal:
```bash
# Fabric containers up: one orderer, eight peers, and the chaincode service
docker ps --format '{{.Names}}'

# API health — reports the real network
curl -s http://127.0.0.1:8000/blockchain/health
# {"status":"healthy","peers":8,"consensus":"RAFT (Hyperledger Fabric)","chaincode":"ehr",...}
```

Then open **http://localhost:3000** and run the end-to-end flow:

1. Sign in as the patient — `patient@ehr.io / patient` — and upload a record.
2. Sign in as the doctor — `doctor@ehr.io / doctor` — and request access; the read
   is blocked until consent.
3. Back as the patient, grant the request.
4. As the doctor, open the record — it now decrypts and reads.
5. As the admin — `admin@ehr.io / admin` — open the **Blockchain** page and see the
   real Fabric block numbers and transaction hashes. (The admin has an
   oversight-only role: it can view the audit log and blockchain but cannot read
   record content or decrypt anything.)

Every upload becomes a `RegisterEHR` invoke, every grant/revoke a
`GrantConsent`/`RevokeConsent` invoke. Each write takes ~2–3 s — that is real
endorsement + ordering, not a bug.

---

## Running in VS Code

1. **Open the folder** `~/EHR/ehr-frontend` (or `~/EHR/ehr-system`).
2. Install the **Python** extension; `Ctrl+Shift+P` → *Python: Select Interpreter*
   → choose `.venv/bin/python`.
3. Open a terminal (`` Ctrl+` ``) and run `bash start-dev.sh --full` from `~/EHR`.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| **Register/login → "Network error"** | Backend not running on :8000 | Check `curl localhost:8000/blockchain/health`; restart `bash start-dev.sh --full`. |
| **Fabric will not start** | Missing Docker access | Re-run the Docker permission command in Section 2, then retry. |
| **`namespace ehr is not defined`** | Chaincode not committed / ledger reset | Re-run `bash ehr-system/fabric-4org/net4org.sh up && bash ehr-system/fabric-4org/deploy_cc.sh`. |
| **`ChunkLoadError` / page loads unstyled** | Stale Next.js dev build | `cd ehr-frontend && rm -rf .next` then restart; hard-refresh (`Ctrl+Shift+R`). |
| **`Address already in use` (:3000 / :8000)** | An old server is still running | `fuser -k 3000/tcp` / `fuser -k 8000/tcp`. |
| **Report preview shows a 500 / IPFS error** | Content is encrypted on the local node | Fixed in-app: preview fetches via the access-gated backend endpoint. Hard-refresh. |
| **Uploaded records vanish after a restart** | Backend app-state is in-memory | Expected for the demo. The on-chain pointers and IPFS blobs persist. |

---

## Stop / reset

```bash
# stop the API + frontend
fuser -k 3000/tcp 8000/tcp 2>/dev/null

# tear down the 4-org Fabric network
bash ~/EHR/ehr-system/fabric-4org/net4org.sh down

# frontend clean build
cd ~/EHR/ehr-frontend && rm -rf .next
```
