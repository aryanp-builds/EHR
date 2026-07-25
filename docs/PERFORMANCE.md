# Performance Evaluation

This report measures the system across the four areas requested — **record
upload**, **secure storage**, **blockchain transactions**, and **access control**
— plus the underlying cryptographic primitives, and compares the results to the
base paper (Guo et al., IEEE TNSM 2023).

All numbers below are **measured on this machine** (not estimates), reproducible
with the two harnesses:

```bash
cd ~/EHR/ehr-system && source .venv/bin/activate
python -m benchmarks.api_bench     # end-to-end operation latency & throughput (API on :8000)
python -m benchmarks.bench all     # cryptographic primitive benchmarks → results/*.csv
```

## Test environment

| | |
|---|---|
| Platform | Linux VM, x86-64 (AVX2), ~9 GB RAM |
| Python | 3.14, pure-Python crypto backend (`py_ecc`, BLS12-381) |
| Ledger | built-in hash-chained ledger (local) |
| Storage | local content-addressed store (IPFS-compatible) |
| API server | Flask development server (single process) |
| Frontend | Next.js 15 dev server |

> The **default pure-Python** crypto and **local** ledger/IPFS are used, so
> absolute cryptographic timings are **slower than the paper's native OpenABE/
> Ursa/Fabric stack**, while the local ledger's transaction rate is **far higher**
> than a real Fabric network. The **shapes and relationships** (constant-size BGW
> header, ABE decrypt growing with attributes, Paillier keygen growing with key
> size, constant Paillier ops) match the base paper.

---

## 1. End-to-end operation performance (what the user experiences)

Measured over the live REST API (`api_bench.py`): 25 uploads, 20 access-control
cycles, 30 reads, 20 logins.

| Operation | Mean | Median | p95 | Min | Max |
|---|---:|---:|---:|---:|---:|
| **Authentication** (login, JWT) | 10.7 ms | 8.4 ms | 54.8 ms | 2.2 ms | 54.8 ms |
| **Record upload** — full pipeline (encrypt → IPFS → ledger tx) | **462.2 ms** | 459.2 ms | 507.1 ms | 366.0 ms | 652.5 ms |
| **Access request** (create on-chain tx) | 3.1 ms | 2.6 ms | 6.3 ms | 1.8 ms | 6.3 ms |
| **Access grant** (consent + on-chain tx) | 3.0 ms | 2.3 ms | 9.3 ms | 1.8 ms | 9.3 ms |
| **Secure storage read** (access-gated fetch) | 4.2 ms | 3.4 ms | 10.9 ms | 1.7 ms | 11.0 ms |
| **Ledger query** (blockchain health) | 4.5 ms | 2.8 ms | 15.6 ms | 1.9 ms | 15.6 ms |

**Throughput**

| Workload | Throughput |
|---|---:|
| Record uploads (encrypt-bound) | **2.2 ops/s** |
| Access-control decisions (request + grant) | **161 ops/s** |

![End-to-end operation latency](figures/e2e_latency.png)
![Throughput](figures/e2e_throughput.png)

**Reading the numbers**
- **Record upload (462 ms)** is dominated by **MA-ABE encryption** (§3); the IPFS
  write and the ledger transaction each add well under a millisecond (§2). This is
  the "encryption status → IPFS upload → blockchain confirmation" chain of the
  workflow, executed synchronously.
- **Access control is fast (~3 ms)** because a decision is a consent check + a
  ledger append; it comfortably sustains ~160 decisions/s.
- **Secure-storage read (4 ms)** is the access-gated retrieval latency (the
  cryptographic decrypt cost, when performed, is reported separately in §3).

---

## 2. Blockchain transaction performance

The ledger is an append-only, SHA-256 **hash-chained** log; each record
registration, consent grant/deny/revoke, and access event is one transaction
(block).

| Metric | Value |
|---|---:|
| **Transaction confirmation time** (block append, synchronous) | **≈ 0.012 ms** (12 µs) |
| **Ledger write throughput** (2 000 tx) | **≈ 83,900 tx/s** |
| **Ledger query latency** (health/height) | 4.5 ms mean |
| Chain integrity | hash-chain verified ✓ |

Because confirmation is synchronous and in-process, transactions are effectively
**instantly final** here — which is why "blockchain transaction" cost is negligible
inside the 462 ms upload. On a **real Hyperledger Fabric** network (Tier B) the
transaction cost is governed by endorsement + ordering; the base paper measures
that regime (see §5).

---

## 3. Cryptographic primitive performance

### 3.1 MA-ABE / CP-ABE (record confidentiality) — vs. #attributes
| #attributes | Key generation | **Encryption** | **Decryption** |
|---:|---:|---:|---:|
| 2 | 104 ms | 364 ms | 1,703 ms |
| 4 | 154 ms | 383 ms | 2,918 ms |
| 6 | 184 ms | 437 ms | 4,028 ms |
| 8 | 223 ms | 492 ms | 5,144 ms |
| 10 | 280 ms | 544 ms | 6,323 ms |

Encryption and key-gen grow **modestly** with policy size; **decryption grows
fastest** (one pairing per satisfied attribute). The default record policy
`(Doctor OR Nurse) AND (Floor in 2–5)` is ~4 attributes → ~383 ms encrypt, which
is the bulk of the 462 ms upload.

![MA-ABE time vs #attributes](figures/maabe_vs_attrs.png)

### 3.2 ABSA (attribute authentication) — aggregate verification vs. #signatures
| #attribute signatures | Aggregate verification |
|---:|---:|
| 1 | 768 ms |
| 2 | 680 ms |
| 4 | 661 ms |
| 8 | 626 ms |

Verification is **near-constant** (single pairing over the aggregated key),
independent of how many attribute signatures were combined — matching the paper's
constant-verification result. (Paper reports ~508 ms; our pure-Python pairing is
slightly slower.)

![ABSA aggregate verification vs #signatures](figures/absa_verify_vs_count.png)

### 3.3 Paillier HE (privacy-preserving analytics)
| Key size | Key generation | | Operation (any input size) | Time |
|---:|---:|---|---|---:|
| 128-bit | 4.8 ms | | Homomorphic add | ~0.011 ms |
| 512-bit | 27.8 ms | | Homomorphic scalar-mul | ~0.018 ms |
| 1024-bit | 121 ms | | Decryption | ~3.0 ms |
| 2048-bit | 386 ms | | | |

Key generation grows **exponentially** with key size; homomorphic operations are
**constant-time** w.r.t. input magnitude — both matching the base paper's Paillier
results.

![Paillier key generation vs key size](figures/paillier_keygen.png)
![Paillier operation time vs input size](figures/paillier_ops.png)

### 3.4 BGW Broadcast Encryption (revocable group sharing)
| #recipients \|S\| | Encryption | Decryption | **Ciphertext header** |
|---:|---:|---:|---:|
| 1 | 57 ms | 567 ms | **384 B** |
| 8 | 56 ms | 565 ms | **384 B** |
| 32 | 62 ms | 581 ms | **384 B** |
| 64 | 62 ms | 569 ms | **384 B** |

**Key result:** the ciphertext header is **constant at 384 bytes** and encryption/
decryption times are **flat** whether broadcasting to 1 or 64 recipients — the
defining efficiency property of broadcast encryption, and the reason it is used for
care-team sharing/revocation (private key size is also constant, 96 B). Setup cost
scales with the universe size (453 ms for n=4 → 2,588 ms for n=64), a one-time cost.

![BGW ciphertext header size is constant vs #recipients](figures/bgw_header_size.png)
![BGW encrypt/decrypt time vs #recipients](figures/bgw_time_vs_recipients.png)
![BGW setup vs universe size](figures/bgw_setup_vs_n.png)

---

## 4. Access-control evaluation

Access is decided by up to four gates (cryptographic ↔ ABSA ↔ **consent** ↔ ACL).
Measured costs:

| Gate | Cost | Notes |
|---|---:|---|
| **Consent decision + ledger record** (REST) | ~3 ms | grant/deny/revoke; 161 decisions/s |
| **ABSA `(t,n)` threshold verification** | ~0.6–0.8 s | anonymous attribute authentication (§3.2) |
| **MA-ABE decryption** (if authorized) | 1.7–6.3 s | payload stays ciphertext without satisfying attributes (§3.1) |
| **ACL rule evaluation** | < 1 ms | XACML-style boolean check |

The **consent gate is the mandatory control** and is cheap; the cryptographic
gates ensure that even a wrongly-granted request cannot yield plaintext without the
right attributes. This is verified functionally: authorized viewer → `200`,
unauthorized → `403`; doctor with consent but wrong attributes → authorized
on-chain yet payload remains encrypted.

---

## 5. Comparison with the base paper

The base paper (Guo et al.) reports, on native OpenABE/Ursa/Fabric hardware:

| Metric | Base paper (reported) | This implementation (measured) |
|---|---|---|
| ABSA individual signing | ~252 ms | signing on same order; **aggregate verify ~0.6–0.8 s** (paper ~508 ms) |
| ABSA aggregate verification | ~508 ms, **constant** in #sigs | **near-constant** (768→626 ms) ✓ same shape |
| MA-ABE key generation (10 attrs) | ~47 ms (native OpenABE) | 280 ms (pure-Python) |
| MA-ABE enc/dec | grows with policy | **grows with policy** ✓ same shape |
| Paillier key-gen 128→2048-bit | 5 ms → 1,071 ms | 4.8 ms → 386 ms; **grows exponentially** ✓ |
| Paillier homomorphic ops | constant vs input size | **constant** ✓ |
| Fabric tx throughput @30 tps send | 27.5 / 17.4 / 13 tps (1/2/3-of-any endorsement) | local ledger ~83.9 k tx/s (not directly comparable) |
| Fabric tx latency | ~0.5 s (1-of-any) | local ledger sub-ms (not directly comparable) |

**Interpretation.** Absolute crypto timings are larger here (pure-Python pairings
vs. the paper's native C/Rust libraries), and the local ledger's throughput/latency
are not comparable to a real Fabric network — but **every functional relationship
the paper establishes is reproduced**: constant ABSA verification, ABE cost growing
with policy size, exponential Paillier key-gen with constant homomorphic ops, and
(as an extension) BGW's constant-size broadcast ciphertext. Running the exact paper
stack (`--absa ursa --abe openabe`, `--backend fabric`) brings the absolute numbers
in line with the native results.

---

## 6. Bottlenecks & takeaways

1. **Upload latency is encryption-bound** (~383 ms of the 462 ms). Mitigations:
   use the **native OpenABE** backend (AES DEM, C pairings), cache ABE ciphertext
   components, or move encryption **client-side**.
2. **Access-control decisions are cheap** (~3 ms, 161/s) — the ledger + consent
   path is not a bottleneck.
3. **Reads and blockchain queries are single-digit-millisecond** — storage
   retrieval and ledger reads are fast.
4. **BGW gives constant-size, O(1)-revocation group sharing** — the right tool
   whenever a *named* set (not an attribute policy) must be served and revoked.
5. **Scaling to production:** swap the Flask dev server for a WSGI server
   (gunicorn/uvicorn workers) to raise upload throughput beyond the current
   single-process 2.2 ops/s, and use real Fabric for Byzantine-fault-tolerant
   finality (at the paper's ~0.5 s latency).
