# Design & Paper Mapping

This document maps the implementation to the paper (Guo et al., IEEE TNSM 2023),
states the cryptographic constructions, and records correctness arguments.

## 1. Paper section → code

| Paper | Section | Implementation |
|---|---|---|
| Initial Setup, Authority Setup, Extract, Sign, Signature/Key Aggregation, Verify | IV-B, V-A | `ehr/absa/absa.py` |
| ABSA (t, n) threshold (Fig. 3) | IV-B | `absa.verify_threshold`, `ehr.common.bls.lagrange_coefficients` |
| MA-CP-ABE Setup/KeyGen/Encrypt/Decrypt | IV-A, VI-A | `ehr/abe/cpabe.py`, `ehr/abe/maabe.py` |
| Access policy → LSSS (boolean + ranges) | IV-A | `ehr/abe/lsss.py` |
| Paillier HE + additive/mult. homomorphism | IV-A | `ehr/paillier/he.py` |
| Insurance claim security claim `Enc(Ma)·Enc(M)⁻¹ = 0` | V-C, Prop. 1 | `he.claim_is_settled` |
| On-chain/off-chain hybrid (Fig. 4) | IV-C | `ehr/app/system.py` |
| IPFS Merkle-DAG storage + one-time URL | IV-C, VI-C | `ehr/storage/` |
| XACML-style ACL, `Rule1` (Fig. 5) | IV-D | `ehr/fabric/model.py`, chaincode |
| Blockchain access-event log (Fig. 9) | IV-D, VI-C | `ehr/fabric/ledger.py`, `chaincode/ehr/ehr.go` |
| Workflow (Fig. 6) | IV-E | `ehr/app/workflow.py` |
| Performance evaluation (Figs. 7, 10–20) | VII | `benchmarks/bench.py` |
| Threat model, security/privacy analysis | V | see §4 below |

## 2. ABSA construction

Groups: BLS12-381, pairing `e : G1 × G2 → GT`, generators `g1, g2`.
Hashes: `H0 : {0,1}* → G2` (hash-to-curve), `H1 : bytes → Z_r`.

* **Authority Setup** — authority *i* draws master `SIK_i ← Z_r`, publishes
  `VK_i = g1^{SIK_i}`.
* **Extract** — participant signing scalar `sk_{i,GID} = SIK_i · H1(GID‖attr)`;
  the matching public key `VK_{i,GID} = VK_i^{H1(GID‖attr)}` is publicly
  derivable, but only the authority can produce `sk`.
* **Sign** — `σ_i = H0(m)^{sk_i} ∈ G2`.
* **Aggregate** — coefficients `c_i = H1(i, VK_1‖…‖VK_n)` (rogue-key defense);
  `σ_A = ∏ σ_i^{c_i}`, `VK_agg = ∏ VK_i^{c_i}`.
* **Verify** — `e(g1, σ_A) = e(VK_agg, H0(m))`.
* **(t, n) threshold** — accept iff the aggregate is valid **and** the presented
  subset size `≥ t`.

**Correctness.** `e(g1, σ_A) = ∏ e(g1, H0(m)^{c_i sk_i}) = ∏ e(g1^{c_i sk_i}, H0(m))
= e(∏ VK_i^{c_i}, H0(m)) = e(VK_agg, H0(m))`. The pairing check holds for any
fixed coefficient set, so Lagrange coefficients (eqs. 4–6) can be substituted for
`c_i` to realise the general threshold construction. Verified by
`tests/test_absa.py` (valid/forged/wrong-message/tampered/threshold cases).

## 3. MA-CP-ABE construction

Small-universe CP-ABE on the asymmetric pairing. Master `alpha, a`; per-attribute
secret `t_x` (held by the owning authority), public `T1_x = g1^{t_x}`.

* **KeyGen(S)** — per-user `t`; `K = g2^{alpha+at}`, `L = g2^{t}`,
  `K_x = L^{t_x}` (each authority computes its own `K_x` from `L` without ever
  learning `t`, and the coordinator never learns `t_x`).
* **Encrypt(policy, κ)** — LSSS `(M, ρ)`; secret `s` shared as `λ_i = M_i·v`;
  `Ct = κ·e(g1,g2)^{alpha·s}`, `C0 = g1^{s}`,
  `C_i = (g1^{a})^{λ_i}·T1_{ρ(i)}^{-r_i}`, `D_i = g1^{r_i}`.
* **Decrypt** — with reconstruction coefficients `ω_i` (`∑ω_iλ_i = s`):
  `B = ∏ (e(C_i,L)·e(D_i,K_{ρ(i)}))^{ω_i} = e(g1,g2)^{a t s}`,
  `A = e(C0,K) = e(g1,g2)^{s(alpha+at)}`, `κ = Ct·B/A`.

**KEM/DEM.** `κ ∈ GT` is KDF'd to a 32-byte key; EHR bytes are sealed with an
encrypt-then-MAC stream DEM (`ehr/abe/dem.py`).

**Collusion resistance** comes from the fresh per-user `t`: components from two
different users' keys do not combine (`tests/test_maabe.py::test_collusion_is_prevented`).

**Policy language.** Monotone boolean `and`/`or` over string attributes, plus
numeric ranges (`Floor in 2-5` → OR of `Floor:2..Floor:5`). Converted to an LSSS
matrix by the Lewko–Waters algorithm; satisfaction and reconstruction use modular
linear algebra over `Z_r` (`ehr/abe/lsss.py`).

## 4. Security & privacy properties (paper §V) realised here

* **EHR never on-chain** — only the encrypted blob's IPFS CID and the access log
  are recorded (`register_ehr` stores a CID, not data).
* **Anonymous authentication** — ABSA proves attribute possession without
  revealing identity; signatures are aggregated so the verifier sees one short
  multi-signature.
* **Fine-grained access control** — MA-ABE policy + on-chain ACL are enforced
  independently (defense in depth): an ACL `ALLOW` still cannot decrypt without
  satisfying ABE attributes (`test_e2e.py::test_authorized_but_wrong_abe_attributes_cannot_decrypt`).
* **Traceability** — every decision (allow/deny) is an immutable, hash-chained
  event; tampering breaks `verify_chain()`.
* **Privacy-preserving analytics** — Paillier lets the insurer compute on
  ciphertext and settle a claim without seeing plaintext (§V-C).

## 5. Comparison with other systems (paper Table I)

| Scheme | Blockchain | Access control | Data encryption | Off-chain | Consensus | Platform |
|---|---|---|---|---|---|---|
| EHRChain [27] | Permissioned | SHDPCPC-ABE | CP-ABE | IPFS | PBFT | Fabric |
| Healthchain [21] | Permissionless | ✗ | AES | ✗ | PBFT | Bitcoin-like |
| Fortifiedchain [24] | Permissioned | Ring-based AC | ✗ | Edge+IPFS | PoS | Ethereum |
| Medge-chain [23] | Permissioned | ✗ | ✗ | Edge | ✗ | ✗ |
| BEdgeHealth [25] | Permissioned | ✗ | ✗ | Edge | ✗ | ✗ |
| BIoTHR [51] | ✗ | Swarm Exchange | PKI | Swarm Node | ✗ | ✗ |
| ABMS-EHR [7] | Permissioned | ABMS | MA-ABE | Edge | Kafka | Fabric |
| **Paper / this project** | Permissioned | **MA-ABSA** | **MA-ABE + HE** | **Edge+IPFS** | Raft/Kafka | Fabric |

This project provides the paper's row: MA-ABSA access control, MA-ABE + Paillier
HE encryption, edge + IPFS off-chain storage, on a Hyperledger Fabric ledger.

## 6. Benchmarks vs. the paper (indicative, this hardware)

| Quantity | Paper | This project | Trend |
|---|---|---|---|
| ABSA sign / attribute | ~252 ms | ~74 ms | same order |
| ABSA aggregate verify | ~508 ms | ~600 ms | **constant vs. #sigs** ✓ |
| Verify vs. #individual sigs | constant (Fig. 20) | constant (~655 ms) | ✓ |
| MA-ABE keygen (10 attrs) | ~47 ms | ~285 ms | linear in #attrs ✓ |
| Paillier keygen 128→2048 bit | 5→1071 ms | 1→395 ms | exponential ✓ |
| Paillier op time vs input size | constant (Fig. 12) | constant | ✓ |

Absolute times differ (pure-Python pairings vs. native C/Rust libraries), but
every qualitative trend the paper relies on is reproduced. See `results/`.

## 7. Exact paper stack: building the real Ursa and OpenABE

The paper's ABSA module used **Hyperledger Ursa** and its MA-ABE module used
**OpenABE**. Both are unmaintained and do not build out-of-the-box on a modern
toolchain (Ubuntu 26.04 / gcc-15 / cmake-4 / OpenSSL-3). This project builds
both anyway; the exact fixes are scripted in `scripts/setup_ursa.sh` and
`scripts/setup_openabe.sh` and summarised here.

### 7.1 Hyperledger Ursa (ABSA backend, `ehr/absa/ursa_absa.py`)

* Built from crate `ursa 0.3.7` with **only** the `bls_bn254` feature (the
  `bls` module — `Generator/SignKey/VerKey/Signature/MultiSignature/Bls` — is
  gated on `bls_bn254`; the pure-Rust `amcl` backend avoids native openssl/
  libsodium). A thin Rust CLI (`.tools/ursa-absa`) exposes
  setup/keygen/sign/aggregate/verify-multi as JSON; Python drives it by
  subprocess. Ursa's BN254 `SignKey` needs a 32-byte seed, so keys are derived
  as `sk = SignKey(seed = SHA-256(gid|attribute))`, binding them to the GID.
* `MultiSignature` + `verify_multi_sig` is BLS multi-signature with verkey
  aggregation — exactly the ABSA aggregate; the `(t, n)` threshold gate is
  applied on top in Python.

### 7.2 OpenABE (MA-ABE backend, `ehr/abe/openabe_abe.py`)

OpenABE bundles and builds OpenSSL 1.1.1, RELIC and googletest. Fixes:

* **RELIC**: `-DCMAKE_POLICY_VERSION_MINIMUM=3.5` (cmake-4 removed pre-3.5
  policy compatibility); the vendored Makefile hardcoded `ARCH=ARM WSIZE=32`
  (corrected to `X64`/`64` for x86-64); `ARITH=gmp → easy` (no system GMP);
  gcc-15 error-downgrade flags; and RELIC's blake2 `RLC_ALIGNME(64)` neutralised
  (gcc-15 rejects arrays of an over-aligned struct whose size isn't a multiple
  of the alignment). The blake2 patch must be applied *after* extraction and the
  source dir touched so the tarball rule doesn't re-extract over it.
* **googletest**: `-DCMAKE_POLICY_VERSION_MINIMUM=3.5`.
* **OpenABE**: force-include `<cstdint> <stdexcept> <string> <cstring>
  <cstdlib> <memory>` (gcc-15 dropped the transitive includes these headers
  relied on) — injected via `make CXX="g++ -include …"` because `Makefile.common`
  assigns `CXXFLAGS :=` and would otherwise ignore the environment; plus local
  `bin/{bison,flex}` symlinks (the Makefile calls `./bin/bison`).

The wrapper drives the paper's exact CLI (`oabe_setup -s CP -p org1`,
`oabe_keygen … -i "Female|Nurse|Floor=3" -o alice`, `oabe_enc … -e "((Doctor or
Nurse) and (Floor in (2-5)))"`, `oabe_dec`). OpenABE's numeric range `in (a-b)`
is **exclusive** of both bounds; the pure-Python LSSS backend matches this so
the two behave identically (`Floor in 2-5` ≡ floors 3, 4).

### 7.3 Selecting backends

`EHRSystem(absa_backend=…, abe_backend=…)`; `get_absa()` / `get_abe()` accept
`"python"`, `"ursa"`/`"openabe"`, or `"auto"` (real if built, else Python).
The workflow exposes `--absa` and `--abe`; the test suite runs the real backends
when built (`tests/test_ursa_absa.py`, `tests/test_openabe.py`) and skips them
otherwise.
