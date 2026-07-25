# Encryption Techniques — What Is Used and Why

This document specifies **exactly which cryptographic techniques the system uses**,
**whether a broadcast-encryption scheme is employed**, and the **rationale** for
each choice. All schemes are implemented and exercised by the test suite; file
references point at the implementation.

---

## 1. At a glance

| Purpose | Technique | Type | Implemented in |
|---|---|---|---|
| **EHR confidentiality (primary)** | **Multi-Authority Ciphertext-Policy ABE (MA-ABE / CP-ABE)** | Attribute-based public-key encryption | [`ehr/abe/`](../ehr-system/ehr/abe) |
| **Bulk record/file encryption** | **Symmetric DEM** (encrypt-then-MAC) under a CP-ABE-wrapped key | Hybrid **KEM/DEM** | [`ehr/abe/dem.py`](../ehr-system/ehr/abe/dem.py) |
| **Group / care-team sharing** | **BGW Broadcast Encryption** | **Broadcast encryption** | [`ehr/broadcast/bgw.py`](../ehr-system/ehr/broadcast/bgw.py) |
| **Compute on encrypted data** | **Paillier Homomorphic Encryption** | Additively-homomorphic PKE | [`ehr/paillier/he.py`](../ehr-system/ehr/paillier/he.py) |
| **Anonymous authentication** | **Attribute-Based Signature Aggregation (ABSA)** | Digital signatures *(not encryption)* | [`ehr/absa/`](../ehr-system/ehr/absa) |
| **Transport / session** | **TLS** (Fabric) + **JWT** bearer tokens (REST) | Channel & token security | `ehr/web/api.py`, Fabric |

**Short answer to "which encryption is used?":** the records are protected with
**Attribute-Based Encryption (MA-ABE / CP-ABE)** in a **hybrid KEM/DEM**
construction, **plus a Broadcast-Encryption scheme (BGW)** for one-to-many
revocable sharing, **plus Paillier homomorphic encryption** for privacy-preserving
analytics. Yes — **a broadcast-encryption scheme (BGW) is employed**; the rationale
is in §4.

---

## 2. Primary scheme — Multi-Authority CP-ABE (with KEM/DEM hybrid)

**What it is.** Ciphertext-Policy Attribute-Based Encryption: the patient encrypts
a record under an **access policy** (a monotone boolean formula over attributes),
e.g. `(Doctor OR Nurse) AND (Floor in 2–5)`. Only a key whose attributes satisfy
the policy can decrypt. "Multi-Authority" means attribute keys are issued by
several independent authorities (hospital HR, facilities, …), removing a single
trusted key-generation centre.

**How records are actually encrypted (hybrid KEM/DEM).** CP-ABE is expensive and
only encrypts group elements, so it is used as a **Key-Encapsulation Mechanism
(KEM)**:
1. Pick a random symmetric key `κ` (a GT element → KDF → 256-bit key).
2. Encrypt the record bytes with a fast **Data-Encapsulation Mechanism (DEM)** —
   an authenticated **encrypt-then-MAC** stream cipher (SHAKE-256 keystream +
   HMAC-SHA-256) ([`dem.py`](../ehr-system/ehr/abe/dem.py)); the real OpenABE
   backend uses AES.
3. Wrap `κ` under the CP-ABE policy.
   A stored record = `CP-ABE(κ)` ‖ `DEM_κ(record)`.

**Backends.** A faithful pure-Python CP-ABE on the BLS12-381 pairing
(Lewko–Waters LSSS for arbitrary policies, per-authority secret attribute keys,
split key generation, collusion resistance) is the default; the **real OpenABE**
CLI is a drop-in alternative. Both enforce identical semantics, including
OpenABE's exclusive numeric-range rule (`Floor in (2–5)` ≡ floors 3, 4).

**Rationale.**
- **Fine-grained, policy-based access without naming recipients.** The patient
  encrypts once to a *property* ("any cardiologist on floors 2–5"), not to a fixed
  list — exactly the healthcare requirement in the base paper.
- **Multi-authority** avoids a single point of key-escrow compromise.
- It is the **scheme mandated by the base paper** (Guo et al., MA-ABE for EHR
  ciphertext), so using it keeps the implementation faithful.
- **Hybrid KEM/DEM** is standard practice: ABE on a short key + symmetric cipher
  on the payload gives arbitrary-size, high-throughput encryption while keeping
  ABE's policy expressiveness.

---

## 3. Consent gate over encryption

Encryption alone is not the access decision. Access is **completely consent-based**:
even a doctor whose attributes satisfy the policy is denied unless the patient
holds an **active, revocable `Consent`** for that exact `(record, requester,
operation)`. So confidentiality has two independent layers — **cryptographic**
(can you decrypt?) and **consent** (did the owner allow you?) — and the owner is
always in control. Enforced on-chain in
[`chaincode/ehr/ehr.go`](../ehr-system/chaincode/ehr/ehr.go) and mirrored in the
REST layer (`/records/{id}/content` returns `403` without consent).

---

## 4. Broadcast Encryption — **yes, BGW is employed**

**Is a broadcast-encryption scheme used?** **Yes.** The system implements the
**Boneh–Gentry–Waters (BGW)** public-key broadcast-encryption scheme
([`ehr/broadcast/bgw.py`](../ehr-system/ehr/broadcast/bgw.py)), exposed as a
"share an EHR with a **revocable care team**" workflow
(`python -m ehr.app.workflow broadcast`).

**What it is.** Broadcast encryption encrypts *once* to an explicitly chosen
**set S of recipients**; only members of S can decrypt, and S can be changed
(revocation) by re-broadcasting — with a **constant-size ciphertext header**
regardless of how many recipients there are.

**How it differs from ABE (and why we have both).**

| | CP-ABE (primary) | BGW Broadcast Encryption (this) |
|---|---|---|
| Encrypt *to* | a **policy over attributes** | an **explicit recipient set** `{Dr A, Nurse B, …}` |
| Recipient known at encrypt time? | No — any attribute-holder qualifies | Yes — you name the members |
| Revocation | change policy / consent | re-broadcast to `S \ {revoked}` |
| Ciphertext header size | grows with policy | **constant (384 B)**, independent of `|S|` |

**Rationale for including a broadcast scheme.**
- **Care-team / group sharing** is a natural EHR pattern the attribute model
  handles awkwardly: a patient wants *these specific clinicians* to see a record,
  and to **revoke one** without re-encrypting for everyone else.
- BGW gives **O(1) revocation cost** and a **constant-size ciphertext** even as the
  team grows — measured at **384 bytes for 1…64 recipients** (see PERFORMANCE.md).
  A naive "encrypt separately per recipient" or an OR-of-identities ABE policy
  grows linearly; BGW does not.
- It complements, not replaces, CP-ABE: **CP-ABE for property-based access,
  BGW for named-set access**. Broadcast encryption is formally a special case of
  ABE, so the two live side-by-side cleanly.

BGW is an **extension beyond the base paper** (which uses ABE + Paillier); it was
added specifically to answer the group-sharing / revocation requirement.

---

## 5. Paillier Homomorphic Encryption (compute-on-ciphertext)

**What it is.** An additively-homomorphic public-key scheme:
`Enc(a)·Enc(b) = Enc(a+b)` and `Enc(a)^k = Enc(a·k)`. Wraps the audited `phe`
library ([`ehr/paillier/he.py`](../ehr-system/ehr/paillier/he.py)).

**Rationale.** It realises the base paper's **privacy-preserving analytics /
insurance-claim settlement**: an insurer (or analytics service) computes over
**encrypted** biometric values and settles a claim (`Enc(M_a)·Enc(M)⁻¹ = Enc(0)?`)
**without ever decrypting** the patient's data. This is the paper's Section V-C
construction and is not achievable with ABE or symmetric encryption alone.

---

## 6. ABSA — authentication, not encryption (for completeness)

**Attribute-Based Signature Aggregation** ([`ehr/absa/`](../ehr-system/ehr/absa))
is a **signature** scheme, included because the base paper pairs it with the
encryption. A patient proves possession of a `(t, n)` **threshold** of attributes
(e.g. driver-license, insurance-id, patient-id) **anonymously**, and the per-
attribute BLS signatures aggregate into one short multi-signature verified with a
single pairing. Backend: real **Hyperledger Ursa** (BLS/BN254) or a pure-Python
BLS12-381 fallback. It authenticates *who may request*; it does **not** encrypt data.

---

## 7. Curves, primitives & security notes

- **Pairing curve:** BLS12-381 (asymmetric, Type-III) for the pure-Python CP-ABE,
  BGW, and ABSA fallback (`py_ecc`); BN254 for the real Ursa ABSA.
- **Hashes / KDF / MAC:** SHA-256/512, SHAKE-256, HMAC-SHA-256.
- **Symmetric DEM:** encrypt-then-MAC (SHAKE-256 keystream + HMAC-SHA-256) in the
  Python backend; **AES** in OpenABE. Authenticated: tampering fails the MAC.
- **Transport:** JWT bearer tokens (with refresh) on the REST API; mutual TLS
  between Fabric peers/orderer.

> **Reference-implementation caveat.** These constructions are **correct and
> functional** and demonstrate the exact schemes and their security properties,
> but the code is **not hardened** (no constant-time guarantees, no HSM/key-management,
> no side-channel resistance). For production one would substitute audited,
> hardware-backed primitives (e.g. AES-GCM DEM, vetted ABE/BE libraries, KMS).
> Do not use with real patient data.

---

## 8. Summary — the answer, restated

- **Primary encryption:** Multi-Authority **CP-ABE** (attribute-based), used as a
  **KEM** with a symmetric **DEM** for the record bytes.
- **Broadcast encryption:** **Yes — BGW** is implemented, for revocable one-to-many
  care-team sharing with constant-size ciphertext.
- **Homomorphic encryption:** **Paillier**, for privacy-preserving analytics.
- **Chosen because** they map directly to the EHR requirements — property-based
  access (ABE), named-group revocable access (BGW), and compute-on-encrypted-data
  (Paillier) — and because ABE + Paillier are the schemes specified by the base
  paper, with BGW added to cover group sharing/revocation.
