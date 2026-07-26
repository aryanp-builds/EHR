# Broadcast Encryption vs Ring-LWE — Comparison (Task 3)

Which encryption is best for sharing a health record's key with a care-team:
**BGW broadcast encryption** (what the prototype uses) or **Ring-LWE**, a
post-quantum lattice scheme? Both were implemented and measured on the same
machine; this document reports the results and the conclusion.

> Code: `ehr/broadcast/bgw.py`, `ehr/lattice/ringlwe.py`.
> Benchmark: `python -m benchmarks.broadcast_vs_ringlwe`.

---

## 1. What each one is (in one line)

- **BGW broadcast encryption** — encrypt a record's key **once to a whole group**
  of named recipients; only members can decrypt; the ciphertext stays the **same
  small size** no matter how many people are in the group.
- **Ring-LWE** — a **post-quantum** public-key scheme. It encrypts to **one
  recipient at a time**, so sharing with a group means one ciphertext per member.

They solve slightly different problems, so we compare them on the shared task:
**give a 256-bit record key to a care-team of size |S|.**

---

## 2. Test setup

- Same machine, Python reference implementations, averaged over repeated runs.
- Message: one 256-bit symmetric record key.
- Group sizes tested: 1, 2, 4, 8, 16, 32, 64 members.
- BGW: universe of 64 users, encrypt once to the set.
- Ring-LWE: parameters n = 256, q = 12289 (correct decryption, post-quantum
  margin); encrypt the key to each member separately.

---

## 3. Results (measured)

### 3.1 Core properties

| Property | BGW Broadcast | Ring-LWE (post-quantum) |
|---|---|---|
| Security assumption | Classical pairings — **broken by a quantum computer** | Lattice (Ring-LWE) — **post-quantum** |
| Recipients per ciphertext | the whole set S | one (per member) |
| Ciphertext size vs group size | **constant** | **linear** (grows with group) |
| Public / secret key size | ~96 B secret key | 1024 B public / 64 B secret |
| Key generation | one-time system setup | 4.2 ms |
| Encrypt (one operation) | 127.0 ms | **11.8 ms** |
| Decrypt (one operation) | 831.8 ms | **4.5 ms** |
| Revocation | **O(1)** — re-broadcast to S minus the member | re-encrypt to the new set |

### 3.2 Total ciphertext size vs group size

| Care-team size \|S\| | BGW total (bytes) | Ring-LWE total (bytes) |
|---:|---:|---:|
| 1 | **432** | 1,024 |
| 2 | **432** | 2,048 |
| 4 | **432** | 4,096 |
| 8 | **432** | 8,192 |
| 16 | **432** | 16,384 |
| 32 | **432** | 32,768 |
| 64 | **432** | 65,536 |

![Total ciphertext size vs group size](../ehr-system/results/broadcast_vs_ringlwe.png)

---

## 4. Analysis — which wins on each point

- **Size / bandwidth (large groups): BGW wins, decisively.** BGW stays 432 bytes
  for 1 or 64 members; Ring-LWE reaches 64 KB for 64 members (150× larger).
- **Speed per operation: Ring-LWE wins.** Its encrypt (11.8 ms) and especially
  decrypt (4.5 ms) are far faster than BGW (127 ms / 832 ms). BGW decryption is
  the slowest single operation in the comparison.
- **Future security: Ring-LWE wins, and this matters a lot for health data.**
  BGW's pairing security is broken by a quantum computer (Shor's algorithm).
  Health records must stay confidential for decades, so an adversary could store
  ciphertext today and decrypt it later ("harvest now, decrypt later"). Ring-LWE
  resists this.
- **Revocation: BGW wins.** Removing one member is a single constant-size
  re-broadcast; Ring-LWE re-encrypts for the remaining members.

---

## 5. Conclusion — which is best?

**There is no single winner; the best choice depends on what you optimise for.**

- **For efficient sharing with large care-teams today**, **BGW broadcast
  encryption is best**: constant-size ciphertext and O(1) revocation make it the
  right tool when a *named group* must be served and updated. This is why the
  prototype uses it.
- **For long-term confidentiality against future quantum attackers**, **Ring-LWE
  is best**: it is post-quantum secure and, per operation, actually faster. Its
  weakness is size — the ciphertext grows with the group.

**Recommendation for this EHR system:** keep **BGW broadcast** for everyday
group sharing because of its constant size and cheap revocation, but treat its
lack of post-quantum security as a real long-term risk. The ideal solution is a
**post-quantum broadcast scheme** — combining BGW's constant-size group sharing
with Ring-LWE's quantum resistance. That combination does not exist in the
prototype today and is proposed as the **innovation direction (Task 7)**.

| If your priority is… | Choose |
|---|---|
| Smallest size for big groups | **BGW broadcast** |
| Cheap member revocation | **BGW broadcast** |
| Fastest encrypt/decrypt | **Ring-LWE** |
| Protection against future quantum attacks | **Ring-LWE** |
| Both (small size **and** quantum-safe) | post-quantum broadcast — **future work** |
