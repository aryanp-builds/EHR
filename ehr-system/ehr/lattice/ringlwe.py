"""
Ring-LWE public-key encryption (post-quantum) — a clean, self-contained
implementation used to compare a lattice scheme against BGW broadcast
encryption (Task 3).

This is the textbook Ring-LWE / LPR encryption scheme over the ring
R_q = Z_q[x] / (x^n + 1):

    KeyGen : a <- R_q uniform,  s,e <- small ;  b = a*s + e ;  pk=(a,b), sk=s
    Encrypt: r,e1,e2 <- small ; u = a*r + e1 ; v = b*r + e2 + encode(m)
    Decrypt: m = round( v - u*s )

It encrypts an n-bit message block (e.g. a 256-bit symmetric key), which is
exactly the KEM use-case we compare against BGW.  Parameters n=256, q=12289
give correct decryption with ternary noise and post-quantum security margin.

This is a reference implementation for benchmarking/comparison — not hardened.
"""
from __future__ import annotations

import secrets
from typing import Dict, List, Tuple


class RingLWE:
    def __init__(self, n: int = 256, q: int = 12289):
        self.n = n
        self.q = q

    # --- ring arithmetic in Z_q[x]/(x^n + 1) ------------------------------
    def _uniform(self) -> List[int]:
        return [secrets.randbelow(self.q) for _ in range(self.n)]

    def _small(self) -> List[int]:
        # ternary noise {-1, 0, 1}
        return [secrets.choice((-1, 0, 1)) for _ in range(self.n)]

    def _mul(self, a: List[int], b: List[int]) -> List[int]:
        """Negacyclic convolution: multiply mod (x^n + 1) and mod q."""
        n, q = self.n, self.q
        res = [0] * n
        for i in range(n):
            ai = a[i]
            if ai == 0:
                continue
            for j in range(n):
                v = ai * b[j]
                k = i + j
                if k < n:
                    res[k] += v
                else:
                    res[k - n] -= v          # x^n = -1
        return [x % q for x in res]

    def _add(self, a, b):
        return [(x + y) % self.q for x, y in zip(a, b)]

    def _sub(self, a, b):
        return [(x - y) % self.q for x, y in zip(a, b)]

    # --- scheme ------------------------------------------------------------
    def keygen(self) -> Tuple[Dict[str, List[int]], List[int]]:
        a = self._uniform()
        s = self._small()
        e = self._small()
        b = self._add(self._mul(a, s), e)
        return {"a": a, "b": b}, s

    def encrypt(self, pk: Dict[str, List[int]], bits: List[int]) -> Dict[str, List[int]]:
        assert len(bits) == self.n
        a, b = pk["a"], pk["b"]
        r, e1, e2 = self._small(), self._small(), self._small()
        half = self.q // 2
        m = [bit * half for bit in bits]
        u = self._add(self._mul(a, r), e1)
        v = self._add(self._add(self._mul(b, r), e2), m)
        return {"u": u, "v": v}

    def decrypt(self, sk: List[int], ct: Dict[str, List[int]]) -> List[int]:
        d = self._sub(ct["v"], self._mul(ct["u"], sk))
        q = self.q
        # bit = 1 iff coefficient is closer to q/2 than to 0 (i.e. in [q/4, 3q/4))
        return [1 if (q // 4) <= (x % q) < (3 * q // 4) else 0 for x in d]

    # --- sizes (bytes) for the comparison ---------------------------------
    def public_key_bytes(self) -> int:
        import math
        coeff = math.ceil(math.log2(self.q) / 8)   # bytes per coefficient
        return 2 * self.n * coeff                   # a and b

    def secret_key_bytes(self) -> int:
        return (self.n + 3) // 4                     # 2 bits per ternary coeff

    def ciphertext_bytes(self) -> int:
        import math
        coeff = math.ceil(math.log2(self.q) / 8)
        return 2 * self.n * coeff                    # u and v
