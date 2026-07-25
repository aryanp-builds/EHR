"""
Low-level BLS12-381 primitives used by the ABSA scheme.

This is a thin, well-documented wrapper over ``py_ecc``'s *optimized*
BLS12-381 backend.  It fixes the group conventions used throughout the
project so the rest of the code can talk in terms of the paper's notation:

    * G1  -- the "small" group; generator ``g1``.  Verification keys live here.
    * G2  -- the "large" group; generator ``g2`` (unused directly but kept for
             completeness).  Signatures and hashed messages live here.
    * GT  -- the target group of the pairing ``e : G1 x G2 -> GT``.
    * H0  -- ``hash_to_G2`` : {0,1}* -> G2   (the paper's H_0 : M -> G_1;
             we place messages in G2 so that ``e(g1, .)`` type-checks — the
             group labelling is a convention, the math is identical).
    * H1  -- ``hash_to_scalar`` : bytes -> Z_r  (the paper's H_1, used to
             derive rogue-key-resistant aggregation coefficients and to
             extract per-attribute signing scalars).

All scalars are reduced modulo the prime group order ``CURVE_ORDER`` (r),
a 255-bit prime.
"""
from __future__ import annotations

import hashlib
from typing import Iterable, Sequence, Tuple

from py_ecc.optimized_bls12_381 import (
    G1,
    G2,
    Z1,
    Z2,
    add,
    multiply,
    neg,
    pairing,
    curve_order,
    eq,
    normalize,
)
from py_ecc.bls.hash_to_curve import hash_to_G2 as _hash_to_G2

# ---------------------------------------------------------------------------
# Group constants
# ---------------------------------------------------------------------------
CURVE_ORDER: int = curve_order            # prime order r of G1, G2, GT (255 bit)
G1_GEN = G1                                # generator of G1
G2_GEN = G2                               # generator of G2
G1_INF = Z1                               # identity of G1
G2_INF = Z2                               # identity of G2

# Domain separation tag for hashing into G2 (RFC 9380 style).
_DST_H0 = b"EHR_ABSA_BLS12381G2_XMD:SHA-256_SSWU_RO_H0_"

# Point types are opaque 3-tuples of field elements coming from py_ecc.
Point1 = Tuple
Point2 = Tuple


# ---------------------------------------------------------------------------
# Scalar helpers
# ---------------------------------------------------------------------------
def rand_scalar() -> int:
    """Return a uniformly random non-zero scalar in Z_r."""
    import secrets

    return 1 + secrets.randbelow(CURVE_ORDER - 1)


def hash_to_scalar(*chunks: bytes) -> int:
    """H1: hash arbitrary byte chunks to a non-zero scalar in Z_r.

    Uses SHA-512 folded into Z_r (64 bytes -> mod r) to keep the modular bias
    negligible for a 255-bit order.
    """
    h = hashlib.sha512()
    for c in chunks:
        h.update(len(c).to_bytes(8, "big"))
        h.update(c)
    val = int.from_bytes(h.digest(), "big") % CURVE_ORDER
    return val or 1


# ---------------------------------------------------------------------------
# Group operations (readable aliases over py_ecc)
# ---------------------------------------------------------------------------
def g1_mul(scalar: int) -> Point1:
    """Return g1^scalar in G1 (i.e. scalar * G1)."""
    return multiply(G1_GEN, scalar % CURVE_ORDER)


def p1_mul(point: Point1, scalar: int) -> Point1:
    """Scalar-multiply a G1 point: point^scalar."""
    return multiply(point, scalar % CURVE_ORDER)


def p2_mul(point: Point2, scalar: int) -> Point2:
    """Scalar-multiply a G2 point: point^scalar."""
    return multiply(point, scalar % CURVE_ORDER)


def p1_add(a: Point1, b: Point1) -> Point1:
    """Group-add two G1 points (i.e. multiply the encoded elements)."""
    return add(a, b)


def p2_add(a: Point2, b: Point2) -> Point2:
    """Group-add two G2 points."""
    return add(a, b)


def p1_sum(points: Iterable[Point1]) -> Point1:
    acc = G1_INF
    for p in points:
        acc = add(acc, p)
    return acc


def p2_sum(points: Iterable[Point2]) -> Point2:
    acc = G2_INF
    for p in points:
        acc = add(acc, p)
    return acc


def hash_to_G2(message: bytes) -> Point2:
    """H0: hash a message to a point in G2 (used for the signed value)."""
    return _hash_to_G2(message, _DST_H0, hashlib.sha256)


def pair(p1: Point1, p2: Point2):
    """Compute the bilinear pairing e(p1, p2) in GT (with final exponentiation).

    Note ``py_ecc.pairing`` takes the G2 argument first, then G1; this helper
    flips it so callers can read left-to-right as e(G1, G2).
    """
    return pairing(p2, p1, final_exponentiate=True)


def pair_eq(p1a: Point1, p2a: Point2, p1b: Point1, p2b: Point2) -> bool:
    """Return True iff e(p1a, p2a) == e(p1b, p2b)."""
    return pair(p1a, p2a) == pair(p1b, p2b)


# ---------------------------------------------------------------------------
# Serialization (compact, for storing keys/signatures on-chain or on disk)
# ---------------------------------------------------------------------------
def point1_to_hex(p: Point1) -> str:
    x, y = normalize(p)
    return f"{int(x):096x}{int(y):096x}"


def point2_to_hex(p: Point2) -> str:
    x, y = normalize(p)
    # FQ2 coordinates each have two integer components.
    xc = x.coeffs if hasattr(x, "coeffs") else (int(x), 0)
    yc = y.coeffs if hasattr(y, "coeffs") else (int(y), 0)
    return "".join(f"{int(c):096x}" for c in (*xc, *yc))


def lagrange_coefficients(x_coords: Sequence[int], at: int = 0) -> list[int]:
    """Lagrange interpolation coefficients evaluated at ``at`` (default 0).

    Given distinct x-coordinates ``x_i`` (1-indexed share ids), returns the
    coefficients ``lambda_i`` such that ``sum_i lambda_i * f(x_i) = f(at)`` for
    any polynomial f of degree < len(x_coords).  Used to realise the paper's
    (t, n) threshold aggregation via Lagrange interpolation (eqs. 4-6).
    """
    coeffs: list[int] = []
    n = CURVE_ORDER
    for i, xi in enumerate(x_coords):
        num = 1
        den = 1
        for j, xj in enumerate(x_coords):
            if i == j:
                continue
            num = (num * ((at - xj) % n)) % n
            den = (den * ((xi - xj) % n)) % n
        coeffs.append((num * pow(den, -1, n)) % n)
    return coeffs
