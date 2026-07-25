# Hybrid Blockchain-Edge Architecture for EHR Management

A working reference implementation of:

> H. Guo, W. Li, M. Nejad, C.-C. Shen, **"A Hybrid Blockchain-Edge Architecture
> for Electronic Health Record Management With Attribute-Based Cryptographic
> Mechanisms"**, *IEEE Transactions on Network and Service Management*, vol. 20,
> no. 2, pp. 1759-1774, June 2023.

It implements all four cryptographic/architectural pillars of the paper and
wires them into the end-to-end workflow of Fig. 6:

| Paper component | This project |
|---|---|
| **ABSA** – Attribute-Based Signature Aggregation (novel, BLS + threshold) | **real Hyperledger Ursa** ([`ehr/absa/ursa_absa.py`](ehr/absa/ursa_absa.py)) + pure-Python fallback ([`ehr/absa/absa.py`](ehr/absa/absa.py)) |
| **MA-ABE** – Multi-Authority Ciphertext-Policy ABE | **real OpenABE** ([`ehr/abe/openabe_abe.py`](ehr/abe/openabe_abe.py)) + pure-Python fallback ([`ehr/abe/`](ehr/abe)) |
| **Paillier HE** – privacy-preserving analytics | [`ehr/paillier/he.py`](ehr/paillier/he.py) |
| **Broadcast encryption** – BGW, encrypt to an explicit revocable user set (extension beyond the paper) | [`ehr/broadcast/bgw.py`](ehr/broadcast/bgw.py) |
| **Off-chain storage** – edge node + IPFS + one-time URL | [`ehr/storage/`](ehr/storage) |
| **On-chain ledger** – Hyperledger Fabric + ACL + access log | [`chaincode/ehr/ehr.go`](chaincode/ehr/ehr.go), [`ehr/fabric/`](ehr/fabric) |
| **Workflow** – Fig. 6 orchestration | [`ehr/app/`](ehr/app) |
| **Experiments** – Section VII figures | [`benchmarks/bench.py`](benchmarks/bench.py) |

---

## Quick start

```bash
cd ehr-system
python3 -m venv .venv && source .venv/bin/activate
pip install -e .            # installs py_ecc, phe, click, requests

# Run the full Fig. 6 workflow end-to-end (local ledger, no Docker needed):
python -m ehr.app.workflow demo

# Run the BGW broadcast workflow (share an EHR with a revocable care team):
python -m ehr.app.workflow broadcast

# Run the test suite (69 tests):
pytest

# Reproduce the paper's performance figures (+ the BGW broadcast benchmark):
pip install matplotlib      # optional, for PNG charts
python -m benchmarks.bench all          # or: python -m benchmarks.bench broadcast
```

The demo prints each stage of the workflow: MA-ABE encryption → IPFS storage →
on-chain CID registration → ABSA threshold authentication → ACL evaluation +
immutable access log → one-time URL → MA-ABE decryption, followed by a Paillier
insurance-claim check on encrypted data.

---

## Architecture

```
   Patient (data owner)                         Data user (doctor / insurer)
        │  EHR bytes                                     ▲  plaintext
        ▼                                                │
   ┌─────────────┐   encrypt (policy)   ┌──────────┐     │ decrypt (attributes)
   │   MA-ABE     │────────────────────▶│ Encrypted│     │
   │  encryptor   │                     │   EHR     │────▶│  MA-ABE key
   └─────────────┘                      └────┬─────┘     │
        │ ABSA sign attributes               │ store     │
        ▼                                     ▼           │
   ┌─────────────┐                     ┌─────────────┐   │ one-time URL → CID
   │ ABSA (t,n)  │  verify threshold   │ IPFS / edge  │◀──┘
   │  authenticate│◀───────┐           │ (off-chain)  │
   └─────────────┘         │           └──────┬──────┘
                           │                  │ CID
                    ┌──────┴──────────────────▼───────────┐
                    │  Hyperledger Fabric (on-chain)        │
                    │  EHR address + ACL rules + access log │
                    └───────────────────────────────────────┘
```

Sensitive EHR data is **never** on-chain: only the encrypted blob's IPFS address
and the immutable access-control log are recorded. See [`docs/DESIGN.md`](docs/DESIGN.md)
for the full mapping to the paper's sections, the cryptographic constructions,
and the correctness arguments.

---

## The cryptography

Two interchangeable backends per scheme — the paper's **real library** and a
**pure-Python fallback** (default; what the test suite runs). Both are exercised
by the test suite and produce identical behaviour, including OpenABE's exclusive
numeric-range semantics (`Floor in (2-5)` ≡ floors 3,4).

* **ABSA** — real **Hyperledger Ursa** BLS multi-signature (BN254) via a Rust
  shim; fallback re-implements the scheme on the BLS12-381 pairing (`py_ecc`):
  per-attribute BLS signatures, rogue-key-resistant aggregation coefficients
  (H1), single-pairing aggregate verification `e(g1, σ_A) = e(VK_agg, H0(m))`,
  and a `(t, n)` threshold gate — matching the paper's equations (1)–(6) and the
  doctor (1-of-3) / researcher (3-of-3) examples.
* **MA-ABE** — real **OpenABE** CP-ABE CLI (`oabe_setup/keygen/enc/dec`);
  fallback is a small-universe, multi-authority CP-ABE on the same asymmetric
  pairing, with a Lewko–Waters LSSS for arbitrary monotone boolean policies,
  numeric range attributes, per-authority secret attribute keys, split key
  generation, collusion resistance, and a KEM/DEM hybrid for arbitrary bytes.
* **Paillier HE** wraps the audited `phe` library and adds the paper's
  Section V-C encrypted claim-settlement check.

> **Exact paper stack.** Every component now runs on the paper's real libraries:
> **Hyperledger Ursa** (BLS BN254) for ABSA, **OpenABE** (CP-ABE CLI) for MA-ABE,
> **Hyperledger Fabric** (Go chaincode) for the ledger, and **kubo/IPFS** for
> off-chain storage. Ursa and OpenABE are both unmaintained and do not build
> out-of-the-box on this toolchain (Ubuntu 26.04 / gcc-15 / cmake-4 /
> OpenSSL-3); the exact patches needed are captured in
> [`scripts/setup_ursa.sh`](scripts/setup_ursa.sh) and
> [`scripts/setup_openabe.sh`](scripts/setup_openabe.sh) (see
> [`docs/DESIGN.md`](docs/DESIGN.md) §7). Faithful pure-Python re-implementations
> of both schemes are also included as the **default backends** (no native build
> required) and are what the test suite exercises by default; select the real
> stack with `--absa ursa --abe openabe`.

Run the full workflow on the **exact paper stack**:

```bash
bash scripts/setup_ursa.sh          # build the Ursa BLS shim (Rust)
bash scripts/setup_openabe.sh       # build OpenABE + deps (patched for gcc-15)
python -m ehr.app.workflow demo --absa ursa --abe openabe
```

## Access control is consent-based

Data access is **completely consent-based**: the patient (data owner) is in
control at all times, and no attribute set or ACL rule can override that. A
request is authorized only if **all** of these hold, checked on-chain in
[`chaincode/ehr/ehr.go`](chaincode/ehr/ehr.go) (and mirrored in the local ledger):

1. **Cryptographic** — the EHR is MA-ABE-encrypted under the patient's policy (or
   BGW-broadcast to a chosen set); without satisfying keys the payload stays
   ciphertext even if every other check passes.
2. **Authentication (ABSA)** — the requester proves the required `(t,n)` threshold
   of attribute signatures.
3. **Patient consent (mandatory gate)** — the data owner must have an **active
   `Consent`** for this exact `(ehr_id, requester, operation)`. Consent is
   **owner-only** (enforced on-chain: only the EHR's `patient_gid` may set it),
   **revocable** at any time, and optionally **time-limited**. No consent →
   `DENY`, regardless of attributes or ACL.
4. **ACL** — any applicable XACML-style rules must also permit the operation.

```bash
python -m ehr.app.workflow demo    # shows: DENY before consent → grant → ALLOW → revoke → DENY
```

Every grant, revocation, and access decision is written immutably to the ledger
(`GrantConsent` / `RevokeConsent` / `RequestAccess`), giving a full consent audit
trail. See [`tests/test_consent.py`](tests/test_consent.py).

## REST API + web frontend

The ehr-system exposes a REST API ([`ehr/web/api.py`](ehr/web/api.py)) that wraps
the real EHRSystem (MA-ABE encryption, IPFS, hash-chained ledger, ABSA, consent)
with JWT auth and CORS, and powers the standalone **Next.js frontend** in
[`../ehr-frontend`](../ehr-frontend):

```bash
pip install flask
python -m ehr.web.api        # API on http://127.0.0.1:8000
# then, in ../ehr-frontend:  npm run dev   (UI on http://localhost:3000)
# or launch both together:   bash ../start-dev.sh
```

The frontend provides role-based dashboards (**Patient / Doctor / Admin**), the
upload → encrypt → IPFS → blockchain pipeline, patient-search + access requests +
consent, the **diagnosis-report cycle** (doctor AI-analysis → report → patient
reads), and admin-only audit + blockchain views. Records are MA-ABE-encrypted and
served access-gated: an authorized viewer gets the content (`200`), everyone else
is denied (`403`).

⚠️ This is a **reference/educational** implementation: constructions are correct
and functional but not hardened or side-channel-resistant. Do not use with real
patient data.

---

## Running the exact paper stack (Fabric + IPFS)

Both are optional — the system runs fully on the local ledger + local
content-addressed store by default. To use the real stack:

### Hyperledger Fabric (verified end-to-end)

Give your user Docker access (either the group, or — if a re-login won't refresh
it — a socket ACL):
```bash
sudo usermod -aG docker $USER        # then a full re-login/reboot, OR:
sudo setfacl -m u:$USER:rw /var/run/docker.sock   # takes effect immediately
```
Then bring the whole thing up and run the demo on the real ledger:
```bash
bash scripts/finish_fabric.sh        # images → network (mychannel) → deploy ehr (CCAAS)
source scripts/fabric_env.sh org1
python -m ehr.app.workflow demo --backend fabric
```

> **Docker 29 note.** The chaincode is deployed as a **Chaincode-as-a-Service**
> (`deployCCAAS`), not the peer-built path (`deployCC`). fabric-peer 2.5.9's
> embedded Docker client speaks an API below Docker 29's minimum (1.44), so the
> peer can't build the chaincode image ("broken pipe"); with CCAAS the image is
> built by the host Docker and the peer just dials the running container. The
> chaincode's `main()` runs as a gRPC server when `CHAINCODE_SERVER_ADDRESS` is
> set (see [`chaincode/ehr/ehr.go`](chaincode/ehr/ehr.go) and its `Dockerfile`).

### IPFS (kubo)

```bash
bash scripts/setup_ipfs.sh                   # starts a local IPFS daemon
export IPFS_API=http://127.0.0.1:5001
python -m ehr.app.workflow demo              # now stores blobs on real IPFS
```

---

## Layout

```
ehr/
  absa/       ABSA scheme (BLS aggregation + (t,n) threshold)
  abe/        MA-ABE: cpabe core, lsss policies, dem, maabe facade
  broadcast/  BGW broadcast encryption (constant-size ciphertext, revocation)
  paillier/   Paillier homomorphic encryption + claim check
  storage/    IPFS client (+ local fallback) and one-time URLs
  fabric/     on-chain model, local ledger, Fabric peer-CLI driver
  app/        EHRSystem orchestrator + CLI workflow (Fig. 6)
  web/        REST API bridge for the Next.js frontend (api.py)
  common/     BLS12-381 primitives
chaincode/ehr/  Go chaincode for Hyperledger Fabric
benchmarks/     performance experiments (Section VII figures)
scripts/        Fabric / IPFS setup
tests/          62 pytest tests
docs/           design notes, paper mapping, and ENCRYPTION.md (how each cipher works)
```
