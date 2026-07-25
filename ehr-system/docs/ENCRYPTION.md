# Encryption techniques in this project — how they work

This system uses **four** different cryptographic techniques, each solving a
different problem. They are *not* interchangeable; the design layers them.

| Technique | Kind | Answers the question | Module |
|---|---|---|---|
| **CP-ABE** | public-key, attribute-based | "who *qualifies* to read this?" (policy over attributes) | [`ehr/abe`](../ehr/abe) |
| **BGW broadcast** | public-key, set-based | "which *specific* users may read this, and how do I revoke one?" | [`ehr/broadcast/bgw.py`](../ehr/broadcast/bgw.py) |
| **KEM/DEM hybrid** | asymmetric + symmetric | "how do I encrypt *bulk data* efficiently?" | [`ehr/abe/dem.py`](../ehr/abe/dem.py) |
| **Paillier HE** | public-key, homomorphic | "how do I *compute on* data without seeing it?" | [`ehr/paillier/he.py`](../ehr/paillier/he.py) |

A fifth primitive, **ABSA** (BLS signatures), is *authentication*, not encryption
— it proves attribute ownership without revealing identity.

Everything below is built on the **BLS12-381 bilinear pairing**
`e : G1 × G2 → GT` with `e(g^a, h^b) = e(g,h)^{ab}` (the "multiply-in-the-exponent"
property that all pairing crypto exploits).

---

## 1. Public-key vs symmetric — and why we combine them (KEM/DEM)

- **Symmetric** encryption (one shared key, e.g. AES) is *fast* but needs both
  sides to already share a secret.
- **Public-key** encryption (a public key encrypts, a private key decrypts) fixes
  key distribution but is *slow* and only encrypts tiny messages.

So real systems use a **hybrid KEM/DEM**:
1. **KEM** (Key Encapsulation): use the public-key scheme to encrypt a fresh,
   random **content key** `κ`.
2. **DEM** (Data Encapsulation): use a fast symmetric cipher under `κ` to encrypt
   the actual (large) payload.

In this project the KEM is CP-ABE or BGW (both output a `GT` key `κ`), and the DEM
([`dem.py`](../ehr/abe/dem.py)) is an authenticated **encrypt-then-MAC** stream
cipher: `keystream = SHAKE-256(encKey‖nonce)` XORed with the data, plus an
`HMAC-SHA-256` tag for integrity. (OpenABE uses AES-GCM for the same role.)

    stored blob  =  KEM(κ)  ‖  DEM_κ(EHR bytes)

---

## 2. CP-ABE — encrypt to a *policy over attributes*

**Ciphertext-Policy Attribute-Based Encryption.** The ciphertext carries a boolean
policy such as `(Doctor OR Nurse) AND Floor∈2–5`. A user holds a key tied to their
*attributes*; they can decrypt **iff their attributes satisfy the policy**. The
encryptor never names individuals — it states *properties*.

How it works (Waters LSSS construction, [`cpabe.py`](../ehr/abe/cpabe.py)):
- The policy is compiled to a **Linear Secret-Sharing Scheme (LSSS)** matrix
  ([`lsss.py`](../ehr/abe/lsss.py)): a random secret `s` is split into shares
  `λ_i`, one per policy row, so that **only** an authorized attribute set can
  linearly recombine the `λ_i` back into `s`.
- Encryption hides `κ` as `Ct = κ · e(g1,g2)^{αs}` and publishes per-row
  ciphertext pieces bound to each attribute's public key.
- A key holder pairs their attribute keys against the matching rows; if their
  attributes satisfy the policy, the pairings recombine to `e(g1,g2)^{αs}`, which
  cancels and reveals `κ`. If not, the shares don't recombine and nothing leaks.
- **Collusion resistance:** every user's key is bound to a per-user secret `t`
  (here `t = H(gid‖α)`, so the GID is a *stable identity* — see
  [the keygen](../ehr/abe/cpabe.py)). Two different users can't pool attribute
  keys, because their `t` values differ.
- **Multi-authority** ([`maabe.py`](../ehr/abe/maabe.py)): different authorities
  own disjoint attribute universes and each contributes `K_x = L^{t_x}` to a
  user's key, with no single trusted key-generator.

---

## 3. BGW broadcast encryption — encrypt to a *set of specific users*

**Broadcast Encryption** answers a *different* question from ABE: encrypt to an
**explicit recipient set** `S = {1,3,5}` of user indices, and be able to **revoke**
a user by simply omitting them next time. Implemented as **Boneh–Gentry–Waters**
(CRYPTO 2005) in [`bgw.py`](../ehr/broadcast/bgw.py).

The clever bit — **constant-size ciphertext**. With secrets `α, γ` and
`g_i = g^{α^i}`:
- Each user `i` gets a **single-element** private key `d_i = g_i^γ`.
- Setup publishes all `g_i` for `i ∈ [1,2n]` **except `g_{n+1}`** — the deliberate
  "gap".
- The content key is `K = e(g,h)^{t·α^{n+1}}`. A **member** `i ∈ S` can produce
  the `α^{n+1}` exponent because their own index contributes the `n+1-i+i = n+1`
  term; every other term cancels. A **non-member** can't reach `α^{n+1}` from the
  published `g_i` (the withheld `g_{n+1}` is exactly what they'd need), so — even
  colluding — they recover a *wrong* key. Security rests on the **Bilinear
  Diffie-Hellman Exponent (BDHE)** assumption.
- The header is just **two group elements** `(C0, C1)` no matter how many
  recipients — verified in the tests (`|S|=1` and `|S|=6` give the same size).

**CP-ABE vs BGW at a glance:**

|  | CP-ABE | BGW broadcast |
|---|---|---|
| Encrypt to | attribute *policy* | explicit *user set* `S` |
| Decryptor named? | no (anonymous by property) | yes (by index) |
| Ciphertext size | grows with policy | **constant** (2 elements) |
| Revocation | re-key / re-policy | **free** — drop index from `S` |
| Best for | "any qualified clinician" | "exactly these clinicians; revoke Bob" |

**Measured behaviour** (from `python -m benchmarks.bench broadcast`):

The ciphertext header stays **constant** (two group elements ≈ 384 B) no matter how
many recipients are in `S` — this is the whole point of the scheme, and why
revocation costs O(1):

![BGW header size is constant in the number of recipients](../results/bgw_header_size.png)

The price paid for that is an O(n) one-time **setup** in the size of the user
universe (private keys and encrypt/decrypt stay cheap):

![BGW setup time grows linearly with the user universe](../results/bgw_setup_vs_n.png)

They compose: use CP-ABE for property-based confidentiality, and BGW when you need
an explicit, revocable recipient list for the same records.

---

## 4. Paillier — compute on *encrypted* data (homomorphic)

**Paillier** ([`he.py`](../ehr/paillier/he.py)) is *additively homomorphic*:

    Dec( Enc(a) · Enc(b) ) = a + b          Dec( Enc(a)^k ) = a·k

So a party holding only the **public** key can compute weighted sums, differences,
etc. on ciphertexts without ever decrypting. The paper uses this so an insurer can
settle a claim by checking `Enc(M_a) · Enc(M)^{-1} == Enc(0)` — confirming two
values are equal **without learning either**. This is the opposite goal from
ABE/BGW: not *access control*, but *blind computation*.

---

## How they fit together in the EHR flow

1. Patient EHR is sealed with **CP-ABE (KEM) + DEM (bulk)** and stored off-chain on
   IPFS; only clinicians whose **attributes** satisfy the policy can open it.
2. For an explicit, revocable care-team share, the same payload can instead be
   sealed with **BGW broadcast** to a chosen set of user indices.
3. Access/authentication is proven with **ABSA** (signatures), logged on
   **Hyperledger Fabric**.
4. Insurers run analytics on **Paillier**-encrypted figures without seeing them.

Run the tests to see each technique exercised:
```bash
pytest tests/test_maabe.py tests/test_openabe.py   # CP-ABE / MA-ABE
pytest tests/test_bgw.py                            # BGW broadcast encryption
pytest tests/test_paillier.py                       # Paillier HE
pytest tests/test_absa.py tests/test_ursa_absa.py   # ABSA signatures
```
