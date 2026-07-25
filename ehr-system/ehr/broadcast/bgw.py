r"""
BGW Broadcast Encryption (Boneh-Gentry-Waters, CRYPTO 2005).

Broadcast encryption lets a sender encrypt to a **dynamically chosen set of
recipients** ``S ⊆ {1..n}`` so that *only* users in ``S`` can decrypt -- and,
crucially, the ciphertext header is **constant size** (two group elements)
regardless of how many recipients are in ``S``.  Revocation is free: to revoke a
user, just leave their index out of ``S`` on the next broadcast.

This complements the project's CP-ABE (which encrypts to a *policy over
attributes*): here we encrypt to an *explicit set of identities*, which is the
natural primitive for "share this record with exactly these clinicians, and be
able to revoke one of them later".

Scheme (BGW1), adapted to the asymmetric BLS12-381 pairing ``e : G1 x G2 -> GT``
----------------------------------------------------------------------------
Let ``g`` generate G1, ``h`` generate G2, and pick secrets ``α, γ ∈ Z_p``.
Write ``g_i = g^{α^i} ∈ G1`` and ``h_i = h^{α^i} ∈ G2``.

* **Setup(n)** publishes
      PK = ( g, {g_i}_{i∈[1,2n]\{n+1}},  h, {h_i}_{i∈[1,n]},  v2 = h^γ )
  and issues each user ``i`` the *single-element* private key
      d_i = g_i^{γ} = g^{γ α^i} ∈ G1.
  The element ``g_{n+1}`` is deliberately **withheld** from PK -- that gap is
  what makes the scheme secure (else anyone could compute the message key).

* **Encrypt(S)** picks ``t ∈ Z_p`` and outputs header ``(C0, C1)`` and key ``K``:
      C0 = h^t
      C1 = ( v2 · ∏_{j∈S} h_{n+1-j} )^t
      K  = e(g_n, h_1)^t   ( = e(g,h)^{t·α^{n+1}} = e(g_{n+1}, h)^t )
  The payload is then sealed with a symmetric DEM under a key derived from ``K``.

* **Decrypt(S, i, d_i)** for a member ``i ∈ S`` recovers ``K`` as
      K = e(g_i, C1) / e( d_i · ∏_{j∈S, j≠i} g_{n+1-j+i},  C0 ).

Correctness (the ``α^{n+1}`` term survives; everything else cancels)::

    e(g_i, C1)      = e(g,h)^{ t·( γα^i + Σ_{j∈S} α^{n+1-j+i} ) }
    e(d_i·∏…, C0)   = e(g,h)^{ t·( γα^i + Σ_{j∈S, j≠i} α^{n+1-j+i} ) }
    ratio           = e(g,h)^{ t·α^{n+1-i+i} } = e(g,h)^{ t·α^{n+1} } = K.

All indices appearing in PK / decryption lie in ``[1,2n]\{n+1}`` (for ``j≠i``,
``n+1-j+i ≠ n+1``), so ``g_{n+1}`` is never needed by an honest party -- but a
non-member cannot manufacture it, which is the crux of collusion resistance
(security rests on the Bilinear Diffie-Hellman Exponent assumption).

Costs: PK is O(n), each private key is **one** G1 element, the header is **two**
group elements (constant), encryption/decryption are O(|S|).
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional

from ehr.common import bls
from ehr.abe import dem


# ---------------------------------------------------------------------------
# Public parameters, keys, ciphertext
# ---------------------------------------------------------------------------
@dataclass
class PublicKey:
    """Broadcast public key (size O(n))."""

    n: int
    g: object                       # generator of G1
    g_pow: Dict[int, object]        # i -> g^{α^i} in G1, for i in [1,2n]\{n+1}
    h: object                       # generator of G2
    h_pow: Dict[int, object]        # i -> h^{α^i} in G2, for i in [1,n]
    v2: object                      # h^γ in G2
    egg_np1: object                 # e(g_n, h_1) = e(g,h)^{α^{n+1}} in GT (cache)


@dataclass
class Header:
    """Constant-size broadcast header (two group elements) + the recipient set."""

    c0: object                      # h^t in G2
    c1: object                      # (v2 · ∏ h_{n+1-j})^t in G2
    recipients: frozenset           # S, carried in the clear so members can decrypt


@dataclass
class BroadcastCiphertext:
    """A full hybrid broadcast ciphertext: BGW header + DEM-sealed payload."""

    header: Header
    body: dem.DemBlob


# ---------------------------------------------------------------------------
# Key-derivation from the GT message key
# ---------------------------------------------------------------------------
def _gt_to_bytes(k: object) -> bytes:
    coeffs = k.coeffs if hasattr(k, "coeffs") else (k,)
    out = bytearray()
    for c in coeffs:
        out += int(c).to_bytes(48, "big")
    return bytes(out)


def derive_dem_key(k: object) -> bytes:
    """KDF the GT broadcast key into a 32-byte symmetric key for the DEM."""
    return hashlib.sha256(b"EHR-BGW-DEM|" + _gt_to_bytes(k)).digest()


# ---------------------------------------------------------------------------
# The scheme
# ---------------------------------------------------------------------------
class BGWBroadcast:
    """Boneh-Gentry-Waters broadcast encryption over BLS12-381.

    A single object plays every role for demonstration: it runs Setup, hands out
    per-user private keys, encrypts to a chosen set, and decrypts as a member.
    In a real deployment ``setup`` is run once by an authority, each ``d_i`` is
    delivered privately to user ``i``, and anyone with ``pk`` can broadcast.
    """

    def __init__(self, n: int):
        if n < 1:
            raise ValueError("n (number of users) must be >= 1")
        self.n = n
        self.pk, self._d = self._setup(n)

    # --- Setup -------------------------------------------------------------
    def _setup(self, n: int):
        p = bls.CURVE_ORDER
        alpha = bls.rand_scalar()
        gamma = bls.rand_scalar()

        # powers[i] = α^i mod p, for i in 0..2n
        powers = [1] * (2 * n + 1)
        for i in range(1, 2 * n + 1):
            powers[i] = (powers[i - 1] * alpha) % p

        # g_i in G1 for i in [1,2n] except n+1 (withheld)
        g_pow = {i: bls.g1_mul(powers[i])
                 for i in range(1, 2 * n + 1) if i != n + 1}
        # h_i in G2 for i in [1,n] (enough for encryption)
        h_pow = {i: bls.p2_mul(bls.G2_GEN, powers[i]) for i in range(1, n + 1)}
        v2 = bls.p2_mul(bls.G2_GEN, gamma)
        egg_np1 = bls.pair(g_pow[n], h_pow[1])          # e(g,h)^{α^{n+1}}

        pk = PublicKey(n=n, g=bls.G1_GEN, g_pow=g_pow, h=bls.G2_GEN,
                       h_pow=h_pow, v2=v2, egg_np1=egg_np1)
        # private key of user i: d_i = g_i^γ  (a single G1 element)
        d = {i: bls.p1_mul(g_pow[i], gamma) for i in range(1, n + 1)}
        return pk, d

    def private_key(self, i: int) -> object:
        """Return user ``i``'s private key ``d_i`` (1..n)."""
        if i not in self._d:
            raise KeyError(f"user index {i} out of range [1,{self.n}]")
        return self._d[i]

    # --- Encapsulate (produce header + message key K) ----------------------
    def encapsulate(self, recipients: Iterable[int]):
        """Return ``(Header, K)`` for the recipient set ``S = recipients``."""
        S = sorted(set(recipients))
        if not S or S[0] < 1 or S[-1] > self.n:
            raise ValueError(f"recipients must be a non-empty subset of [1,{self.n}]")
        pk = self.pk
        t = bls.rand_scalar()

        c0 = bls.p2_mul(pk.h, t)                        # h^t
        acc = pk.v2                                     # v2 · ∏ h_{n+1-j}
        for j in S:
            acc = bls.p2_add(acc, pk.h_pow[pk.n + 1 - j])
        c1 = bls.p2_mul(acc, t)
        K = pk.egg_np1 ** t                             # e(g,h)^{t α^{n+1}}
        return Header(c0=c0, c1=c1, recipients=frozenset(S)), K

    # --- Decapsulate (member i recovers K) ---------------------------------
    def decapsulate(self, header: Header, i: int, d_i: Optional[object] = None):
        """Recover ``K`` as user ``i``.  Returns the GT key (garbage if ``i∉S``)."""
        if d_i is None:
            d_i = self.private_key(i)
        pk = self.pk
        S = header.recipients

        num = bls.pair(pk.g_pow[i], header.c1)          # e(g_i, C1)
        acc = d_i                                       # d_i · ∏_{j≠i} g_{n+1-j+i}
        for j in S:
            if j == i:
                continue
            acc = bls.p1_add(acc, pk.g_pow[pk.n + 1 - j + i])
        den = bls.pair(acc, header.c0)                  # e(…, C0)
        return num / den

    # --- Hybrid: seal / open arbitrary bytes -------------------------------
    def encrypt(self, recipients: Iterable[int], plaintext: bytes) -> BroadcastCiphertext:
        """KEM/DEM: broadcast-encapsulate a key, then DEM-seal ``plaintext``."""
        header, K = self.encapsulate(recipients)
        body = dem.dem_encrypt(derive_dem_key(K), plaintext)
        return BroadcastCiphertext(header=header, body=body)

    def decrypt(self, ct: BroadcastCiphertext, i: int,
                d_i: Optional[object] = None) -> Optional[bytes]:
        """Decrypt as user ``i``.  Returns ``None`` if ``i`` is not a recipient
        (the DEM's HMAC rejects the wrong key)."""
        if i not in ct.header.recipients:
            return None
        K = self.decapsulate(ct.header, i, d_i)
        try:
            return dem.dem_decrypt(derive_dem_key(K), ct.body)
        except ValueError:
            return None
