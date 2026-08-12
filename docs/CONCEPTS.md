# Concepts — Understanding the System in Depth (Task 1)

A layered guide to every concept in this project: first the **plain-English
intuition**, then the **rigorous definition**, then **where it lives in the
code**, then **what to watch when you run it**. Read top-to-bottom once and you
will understand both the paper (Guo et al., *IEEE TNSM* 2023) and this
implementation.

> Companion docs: `DESIGN.md` (paper§→code construction detail),
> `ENCRYPTION.md` (scheme rationale), `METRICS.md` (how we measure),
> `PERFORMANCE.md` (measured numbers).

---

## 0. The problem, in one paragraph

A patient's health record must be **confidential** (only the right people read
it), **owner-controlled** (the patient decides who, and can change their mind),
**tamper-evident** (nobody can silently alter history), and **shareable**
(doctors, labs, insurers need scoped access). No single tool does all of this.
The paper's answer is a **hybrid** design: cheap, immutable *coordination* on a
blockchain; bulk encrypted data *off-chain*; and a stack of **attribute-based
cryptography** that ties access to *properties* ("a cardiologist on floor 3")
rather than named identities.

---

## 1. Hybrid blockchain-edge architecture

**Intuition.** Blockchains are great at *agreeing on facts that can't be changed*
but terrible at *storing big files*. So we split the job: the encrypted record
goes to off-chain storage (IPFS); only a tiny **pointer + access rules** go
on-chain. The "edge" is the layer near the user that does the heavy crypto and
serves data through one-time links.

**Rigorous.** A record `R` is encrypted to `C`, stored off-chain at a
content address `CID = H(C)` (a hash — so the storage layer is itself
tamper-evident). The ledger stores only `(CID, policy, owner, access-log)`.
Reading requires: pass the on-chain checks → fetch `C` by `CID` → decrypt with a
key whose attributes satisfy `policy`. Sensitive bytes are **never** on-chain.

**In code.**
- Off-chain: `ehr/storage/ipfs.py` (`IpfsStore.add_bytes` / `cat`), one-time
  links in `ehr/storage/onetime_url.py`.
- On-chain: `ehr/fabric/ledger.py` (`LocalLedger`) and
  `ehr/fabric/fabric_driver.py` (`FabricLedger`), plus the smart contract
  `chaincode/ehr/ehr.go`.
- Orchestration: `ehr/app/system.py` (`EHRSystem`) wires all layers.

**Watch when running.** In `python -m ehr.app.workflow demo`, the setup line
prints `on-chain EHR address: CID=…` — that CID is all that touches the ledger;
the ciphertext sits in IPFS.

---

## 2. Multi-Authority CP-ABE (the primary encryption)

**Intuition.** Instead of encrypting "to Dr. Bob," you encrypt **to a rule**:
`(Doctor OR Nurse) AND (Floor in 2–5)`. Anyone whose attribute keys satisfy the
rule can decrypt; nobody else can — and you never had to know who they'd be.
"Multi-authority" means different offices issue different attributes (HR issues
"Doctor", Facilities issues "Floor:3"), so there's **no single master key** to
steal.

**Rigorous.** Ciphertext-Policy Attribute-Based Encryption. A policy is a
monotone boolean formula compiled to an **LSSS** access matrix; the message key
is secret-shared across the matrix so that only a satisfying attribute set can
reconstruct it. Because ABE is expensive and only encrypts group elements, it is
used as a **KEM**: pick a random symmetric key `κ`, encrypt the record bytes with
a fast authenticated **DEM**, and wrap `κ` under the policy. Stored blob =
`CP-ABE(κ) ‖ DEM_κ(record)`.

**In code.** `ehr/abe/` — policy/LSSS in `lsss.py`, scheme in `cpabe.py` /
`maabe.py`, the symmetric DEM in `dem.py`, backend selector in `backends.py`
(`get_abe` → pure-Python `py_ecc` default, or real **OpenABE** via
`openabe_abe.py`). Default record policy: `RECORD_POLICY =
"(Doctor or Nurse) and Floor in 2-5"` in `ehr/web/api.py`.

**Watch when running.** Upload a record and look at the evidence panel
(`scripts/demo-evidence.sh`): plaintext N bytes → a much larger **encrypted**
blob on IPFS. Decryption only succeeds for a key satisfying the policy.

---

## 3. Attribute-Based Signature Aggregation (ABSA)

**Intuition.** Before you *read*, you must *prove you're allowed to ask* — but
**anonymously**. ABSA lets a requester prove "I hold at least *t* of these *n*
attributes" (e.g. 2-of-3: patient-id, insurance-id, license) without revealing
*which* ones or *who* they are. Many per-attribute signatures collapse into **one
short signature** checked with a single pairing.

**Rigorous.** BLS signatures over a pairing-friendly curve. Each authority issues
a per-attribute signing key; the requester signs a challenge under each held
attribute; the signatures **aggregate** into one multi-signature verified against
the aggregated public key. A `(t, n)` **threshold** policy governs how many
attributes are required — verification cost is ~constant in the number of
signatures.

**In code.** `ehr/absa/` — `absa.py` (construction), `backends.py`
(`PythonABSA`: `add_authority`, `extract`, `sign`, `verify_threshold`), real
**Hyperledger Ursa** backend in `ursa_absa.py`. BLS primitives in
`ehr/common/bls.py`.

**Watch when running.** The demo prints lines like `ABSA: verified 3 attr
signature(s), threshold 3-of-3 -> PASS`. ABSA is *authentication*, not
encryption — it decides **who may request**, not what they can decrypt.

---

## 4. Paillier Homomorphic Encryption

**Intuition.** Sometimes you want to **compute on data you can't read** — e.g. an
insurer checks that a claimed blood-pressure value matches the recorded one,
without ever seeing either. Paillier lets you add encrypted numbers:
`Enc(a)·Enc(b) = Enc(a+b)`.

**Rigorous.** An additively-homomorphic public-key scheme. `Enc(a)·Enc(b) =
Enc(a+b)` and `Enc(a)^k = Enc(a·k)`. Claim settlement checks
`Enc(M_claim)·Enc(M_recorded)^{-1} = Enc(0)?` on ciphertext only.

**In code.** `ehr/paillier/he.py` (`HeContext.encrypt` / `decrypt`), wrapping the
audited `phe` library.

**Watch when running.** The demo's last block: *"Insurer computes
Enc(claim) − Enc(recorded) … Claim settled (values match): True"* and a
homomorphic sum `(120)+(85) -> 205`, all without decrypting the inputs.

---

## 5. BGW Broadcast Encryption (your extension)

**Intuition.** For a **named care team** ("these 5 clinicians"), CP-ABE is
awkward — you'd want to add/remove specific people and not re-encrypt for
everyone. Broadcast encryption encrypts **once to a chosen set S**; only members
of S decrypt, and the **ciphertext header stays a constant size** no matter how
big S is. Removing someone = re-broadcast to `S \ {person}`.

**Rigorous.** Boneh–Gentry–Waters. `encapsulate(S)` produces a constant-size
header and a shared key; each `i ∈ S` recovers the key from the header + their
private key. Constant-size ciphertext + O(1)-cost revocation are the defining
properties, and are exactly why the **agenda-doc experiments** highlight
broadcast encryption's *economies of scale* under load.

**In code.** `ehr/broadcast/bgw.py` — `BGWBroadcast.encapsulate` /
`encrypt` / `decrypt`, with `PublicKey`, `Header`, `BroadcastCiphertext`.
Workflow: `python -m ehr.app.workflow broadcast`.

**Watch when running.** The BGW benchmark shows the **header is 384 B for 1…64
recipients** — flat. This is the property that makes BGW efficient for
one-to-many (care-team) key sharing.

---

## 6. Consent gate + the smart contract

**Intuition.** Cryptography answers *"can you decrypt?"*; consent answers *"did
the owner allow you?"* — and the **owner always wins**. Even a doctor whose
attributes satisfy the policy is denied without an active patient consent.

**Rigorous.** Access is decided on-chain by up to four gates, in order:
**ABSA** (are you a valid requester?) → **consent** (did the patient grant this
exact record/requester/operation?) → **ACL** (XACML-style rule) → and only then
does the requester's key face the **cryptographic** gate. Consent is revocable;
every request/grant/deny/revoke is an immutable ledger transaction.

**In code.** `chaincode/ehr/ehr.go` (`RequestAccess`, `GrantConsent`,
`RevokeConsent`, `GetAccessLog`), mirrored by `_decide` in `ehr/web/api.py`
(now patient-only — see Task 2/Phase B). Consent is the mandatory control:
`RECORD_POLICY` satisfaction alone never yields plaintext.

**Watch when running.** The demo shows `DENY (no patient consent)` → grant →
`ALLOW (Rule1)` → revoke → `DENY (consent revoked)`, each with an on-chain event
id.

---

## 7. How the pieces fit — end-to-end (paper Fig. 6)

```
Patient                          Ledger (Fabric)            Doctor
  │ encrypt R with CP-ABE(κ)+DEM                              │
  │ store C on IPFS  ──► CID                                  │
  │ register (CID, policy) ───────►  RegisterEHR             │
  │ ABSA-sign attributes                                      │
  │                                                  request ◄─┤ RequestAccess (ABSA checked)
  │                                 DENY (no consent) ────────►│
  │ grant consent ────────────────► GrantConsent             │
  │                                 ALLOW (Rule) ────────────►│ fetch C by CID → CP-ABE decrypt
  │                                                            │ add encrypted Diagnosis
  │ read diagnosis ◄───────────────────────────────────────  │
```

Broadcast (§5) and Paillier (§4) are parallel capabilities layered on the same
storage + ledger.

---

## 8. Bridge to the experiments (Task 4)

Every concept above has a **cost** we measure:
- CP-ABE / ABSA / Paillier / BGW → primitive **latency** vs parameters.
- Register / request / grant / read → end-to-end **latency & throughput**.
- Ciphertext sizes, on-chain tx bytes, BGW header → **communication overhead**.
- Under the agenda-doc **sweep** (10–100 clients × 100–850 tx/s × block
  5/10/15/20) → how latency/throughput/overhead scale, and where broadcast
  encryption's economies of scale appear.

Exact definitions, formulas, and measurement method are in **`METRICS.md`**.
