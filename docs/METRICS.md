# Metrics & Methodology (Task 4)

Precise, reproducible definitions of every quantity we report — **latency,
throughput, communication overhead** — plus the exact **experimental sweep**
mandated by the meeting agenda, and how each number is produced. Anyone should be
able to re-run these and get comparable results.

> Companion: `CONCEPTS.md` (what the operations are), `PERFORMANCE.md` (the
> measured results this methodology produces).

---

## 1. Definitions & formulas

### 1.1 Transaction latency
> *Elapsed time from a client's submission of a transaction request to
> confirmation that the transaction was successfully committed to the ledger.*
> (agenda definition, used verbatim)

For one transaction `k`:  `L_k = t_committed(k) − t_submitted(k)`.

Reported over `N` transactions: **mean**, **median**, **p95**, min, max, std.
p95 (95th percentile) is the tail-latency number that matters for user
experience.

### 1.2 Transaction throughput
> *The number of valid transactions committed per second during the experiment.*

`X = N_committed / T`, where `T` is the measurement window (s). Reported in
**TPS** (transactions/second). Only **committed & valid** transactions count —
rejected/aborted ones do not.

Sanity relation (Little's Law): `N_in-flight ≈ X · L̄`.

### 1.3 Communication overhead
The bytes and round-trips an operation costs on the network. Per operation:

| Component | Definition |
|---|---|
| **On-wire bytes** | Σ(request payload + response payload) across all messages of the op |
| **On-chain bytes** | serialized size of the transaction actually written to the ledger |
| **Ciphertext expansion** | `|ciphertext| / |plaintext|` (storage/transmission blow-up) |
| **Header size** | fixed part of a ciphertext independent of payload (esp. BGW header) |
| **Round complexity** | number of request→response round-trips to complete the op |

Aggregate overhead for a workload = Σ per-operation on-wire + on-chain bytes.

### 1.4 Supporting metrics (paper + agenda)
- **End-to-end operation latency** — per user-facing op (upload, request, grant,
  read): mean/median/p95 (this is `api_bench.py`).
- **Access / response time** — time from an authorized read request to plaintext
  returned.
- **Transaction confirmation time** — ledger-commit component of §1.1.
- **Primitive cost** — keygen/encrypt/decrypt/sign/verify time vs parameter
  (#attributes, key size, #recipients).
- **Ciphertext & key sizes** — bytes, vs parameter.

---

## 2. The experimental sweep (from the meeting agenda)

A **factorial sweep** — we vary three independent variables and measure the three
dependent metrics at each combination.

**Independent variables**
| Variable | Range | Maps to |
|---|---|---|
| Concurrent clients | 10 → 100 users | Caliper `workers` / worker load |
| Transaction send rate | 100 → 850 tx/s | Caliper `rateControl` (fixed-rate) |
| Block size | 5, 10, 15, 20 tx/block | Fabric orderer `BatchSize.MaxMessageCount` |

**Dependent variables (measured):** latency (§1.1), throughput (§1.2),
communication overhead (§1.3).

**Controlled (held constant):** payload size, endorsement policy, hardware, ABE
policy, network topology — recorded alongside each result set.

**Expected trends to reproduce & explain** (agenda):
- Larger blocks → lower average latency (more tx/cycle, amortized block cost).
- High send-rate → larger blocks win on throughput & overhead (batch processing;
  broadcast encryption's economies of scale in key distribution).
- Low send-rate → smaller blocks win (no partially-filled-block waiting).

### 2.1 Setting Fabric block size
The knob is in the orderer batching config (test-network `configtx.yaml`):
```yaml
Orderer:
  BatchSize:
    MaxMessageCount: 10      # <-- transactions per block: set 5 / 10 / 15 / 20
    AbsoluteMaxBytes: 99 MB
    PreferredMaxBytes: 512 KB
  BatchTimeout: 2s           # keep constant so block-fill, not timeout, drives size
```
Re-run one sweep pass per `MaxMessageCount ∈ {5,10,15,20}`. (Note: the agenda's
"mining cycle" wording is PoW-generic; on Fabric/RAFT this is block **batching**,
same knob.)

---

## 3. How each number is measured (tooling)

| Metric group | Tool | File / command |
|---|---|---|
| Crypto primitive cost & sizes | custom | `python -m benchmarks.bench all` → `results/*.csv` |
| End-to-end op latency/throughput | custom | `python -m benchmarks.api_bench` (API on :8000) |
| **Communication overhead** | custom (new) | `python -m benchmarks.comm_overhead` |
| **Load sweep** (§2) latency/TPS | **Hyperledger Caliper** | `caliper/` (connection profile + workload modules) |

### 3.1 Communication-overhead harness (new file)
`benchmarks/comm_overhead.py` (does **not** modify existing benchmarks) will, for
each operation: record request/response byte counts, the on-chain tx size, the
ciphertext expansion ratio, the BGW header size, and the round count — emitting a
CSV + summary table.

### 3.2 Caliper load sweep
- **Network config:** a Fabric *connection profile* generated from the running
  `test-network` (orderer + org1/org2 peers, `mychannel`, chaincode `ehr`).
- **Workload modules (JS):** submit `RegisterEHR` / `RequestAccess` /
  `GrantConsent` transactions.
- **Rate control:** `fixed-rate` at each target TPS (100…850).
- **Workers:** set to the concurrent-client count (10…100).
- **Rounds:** one round per (block-size × rate × clients) cell.
- Caliper reports **Throughput (TPS)** and **Latency (avg/min/max)** per round,
  measured submit→commit — exactly §1.1/§1.2.

---

## 4. Reproducing the full measurement

```bash
cd ~/EHR/ehr-system && source .venv/bin/activate

# (A) primitives + sizes
python -m benchmarks.bench all            # -> results/*.csv, charts

# (B) end-to-end op latency/throughput (API must be running)
python -m benchmarks.api_bench

# (C) communication overhead (new)
python -m benchmarks.comm_overhead        # -> results/comm_overhead.csv

# (D) load sweep with Caliper (per block size)
#     set MaxMessageCount in configtx.yaml, bring the network up, then:
cd ~/EHR/ehr-system/caliper
npx caliper launch manager --caliper-benchconfig benchconfig.yaml \
    --caliper-networkconfig networkconfig.yaml
```
Each result set is stamped with the controlled-variable values (§2) so runs are
comparable.

---

## 5. Reporting format

- **Latency/throughput vs send-rate**, one line per block size (4 lines).
- **Latency/throughput vs #clients**, one line per block size.
- **Communication overhead vs send-rate**, one line per block size.
- **Primitive cost tables** (ABE vs #attrs, Paillier vs key size, BGW vs
  #recipients) — already in `PERFORMANCE.md`.
- Every figure labels the controlled variables and the exact commit/config used.

These feed directly into the Task-8 Word report.
