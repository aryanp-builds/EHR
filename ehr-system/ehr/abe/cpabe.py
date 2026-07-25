"""
CP-ABE cryptographic core (Ciphertext-Policy Attribute-Based Encryption).

This is a small-universe CP-ABE built on the asymmetric BLS12-381 pairing
``e : G1 x G2 -> GT``.  It follows the Waters-style LSSS construction, with
group placements chosen so that every pairing is well-typed for an asymmetric
(Type-III) curve, and per-attribute secrets ``t_x`` held by attribute
authorities (which is what makes the multi-authority layer in ``maabe.py``
possible).

Scheme
------
Global setup picks master scalars ``alpha, a`` and publishes::

    ga1 = g1^a  (G1)     ga2 = g2^a  (G2)     egg = e(g1,g2)^alpha  (GT)

Each attribute ``x`` has a secret ``t_x`` (held by its authority) and public
keys ``T1_x = g1^{t_x} (G1)``, ``T2_x = g2^{t_x} (G2)``.

A user with global id and attribute set ``S`` gets a key::

    t <- Z_r          (per user)
    K = g2^{alpha} * ga2^{t} = g2^{alpha + a t}   (G2)
    L = g2^{t}                                     (G2)
    K_x = L^{t_x} = g2^{t_x t}   for each x in S   (G2)  -- issued by authorities

Encryption of a GT "message key" ``kappa`` under LSSS ``(M, rho)`` picks a
secret ``s`` (shared down the matrix as ``lambda_i = M_i . v``) and outputs::

    Ct  = kappa * egg^{s}         (GT)
    C0  = g1^{s}                   (G1)
    C_i = ga1^{lambda_i} * T1_{rho(i)}^{-r_i}   (G1),   D_i = g1^{r_i} (G1)

Decryption, given reconstruction coefficients ``omega_i`` with
``sum omega_i lambda_i = s``::

    B = prod_i ( e(C_i, L) * e(D_i, K_{rho(i)}) )^{omega_i} = e(g1,g2)^{a t s}
    A = e(C0, K)                                           = e(g1,g2)^{s(alpha+at)}
    kappa = Ct * B / A                                     = Ct * e(g1,g2)^{-alpha s}

which recovers the message key.  See the module docstring in ``absa.py`` for the
analogous correctness style; the algebra is verified by the tests.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List

from ehr.common import bls
from ehr.abe import lsss


# ---------------------------------------------------------------------------
# Parameters and keys
# ---------------------------------------------------------------------------
@dataclass
class GlobalParams:
    """Public system parameters."""

    ga1: object          # g1^a  in G1
    ga2: object          # g2^a  in G2
    egg_alpha: object    # e(g1,g2)^alpha in GT


@dataclass
class SystemSecret:
    """System master secret held by the setup coordinator."""

    alpha: int
    a: int


@dataclass
class UserKey:
    """A user's decryption key."""

    gid: str
    attributes: List[str]
    K: object                      # G2
    L: object                      # G2
    Kx: Dict[str, object] = field(default_factory=dict)   # attr -> G2


@dataclass
class Ciphertext:
    """A CP-ABE ciphertext over a GT message key."""

    policy: str
    Ct: object                     # GT
    C0: object                     # G1
    Ci: List[object]               # G1 per row
    Di: List[object]               # G1 per row
    rho: List[str]                 # attribute per row
    rows: List[List[int]]          # LSSS matrix rows
    cols: int


# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------
def system_setup() -> tuple[GlobalParams, SystemSecret]:
    alpha = bls.rand_scalar()
    a = bls.rand_scalar()
    gp = GlobalParams(
        ga1=bls.g1_mul(a),
        ga2=bls.p2_mul(bls.G2_GEN, a),
        egg_alpha=bls.pair(bls.G1_GEN, bls.G2_GEN) ** alpha,
    )
    return gp, SystemSecret(alpha=alpha, a=a)


def make_attribute_secret() -> int:
    """A fresh per-attribute secret ``t_x`` (held by the owning authority)."""
    return bls.rand_scalar()


def attribute_public_g1(t_x: int) -> object:
    """Public key ``T1_x = g1^{t_x}`` used during encryption."""
    return bls.g1_mul(t_x)


# ---------------------------------------------------------------------------
# Key generation (split between coordinator and authorities)
# ---------------------------------------------------------------------------
def issue_user_core(syssec: SystemSecret, gp: GlobalParams, gid: str):
    """Coordinator step: derive the per-user ``t`` from the global identity
    ``gid`` and build ``K, L``.

    The per-user secret ``t`` binds all of a user's attribute keys together, so
    it must be **unique per user** (collusion resistance) and, for GID to be a
    stable cryptographic identity, **deterministic in the GID**.  We therefore
    set ``t = H(gid || alpha)`` -- a PRF keyed by the coordinator master secret
    ``alpha``.  This gives:

      * same GID  -> same key      (a stable identity, matching the paper's
                                    multi-authority ``H(GID)`` binding);
      * diff GID  -> unrelated key (keys from different users cannot be mixed).

    Crucially ``t`` stays **secret**: it must not be publicly computable, or an
    attacker could forge attribute keys ``K_x = T2_x^{t}`` from the public
    ``T2_x = g2^{t_x}``.  Keying the hash with ``alpha`` keeps ``t`` secret.

    Returns ``(t, K, L)``.  ``t`` stays with the coordinator only long enough to
    hand ``L`` to authorities; it is never revealed to them.
    """
    t = bls.hash_to_scalar(b"CPABE-GID-binder|", gid.encode(),
                           syssec.alpha.to_bytes(32, "big"))
    K = bls.p2_add(bls.p2_mul(bls.G2_GEN, syssec.alpha), bls.p2_mul(gp.ga2, t))
    L = bls.p2_mul(bls.G2_GEN, t)
    return t, K, L


def issue_attribute_key(t_x: int, L: object) -> object:
    """Authority step: ``K_x = L^{t_x}`` (authority never learns ``t``)."""
    return bls.p2_mul(L, t_x)


# ---------------------------------------------------------------------------
# GT message-key helpers
# ---------------------------------------------------------------------------
def random_message_key() -> tuple[object, int]:
    """Return a random GT element ``kappa`` and its scalar witness ``z``.

    ``kappa = e(g1,g2)^z``; only ``kappa`` is used, ``z`` is returned for
    testing/debugging.
    """
    z = bls.rand_scalar()
    kappa = bls.pair(bls.G1_GEN, bls.G2_GEN) ** z
    return kappa, z


def gt_to_bytes(kappa: object) -> bytes:
    """Deterministically serialize a GT (FQ12) element to bytes."""
    coeffs = kappa.coeffs if hasattr(kappa, "coeffs") else (kappa,)
    out = bytearray()
    for c in coeffs:
        out += int(c).to_bytes(48, "big")
    return bytes(out)


def derive_dem_key(kappa: object) -> bytes:
    """KDF a GT message key into a 32-byte symmetric key for the DEM."""
    return hashlib.sha256(b"EHR-CPABE-DEM|" + gt_to_bytes(kappa)).digest()


# ---------------------------------------------------------------------------
# Encrypt / Decrypt of a GT message key
# ---------------------------------------------------------------------------
def encrypt_key(gp: GlobalParams, policy: str, t1_map: Dict[str, object],
                kappa: object) -> Ciphertext:
    """Encrypt GT key ``kappa`` under ``policy``.

    ``t1_map`` provides ``T1_x`` for every attribute appearing in the policy.
    """
    matrix = lsss.policy_to_lsss(lsss.parse_policy(policy))
    n_cols = matrix.cols
    s = bls.rand_scalar()
    # secret-sharing vector v = (s, y2, ..., y_cols)
    v = [s] + [bls.rand_scalar() for _ in range(n_cols - 1)]

    Ct = kappa * (gp.egg_alpha ** s)
    C0 = bls.g1_mul(s)

    Ci: List[object] = []
    Di: List[object] = []
    for i, row in enumerate(matrix.rows):
        lam = sum((row[j] * v[j]) for j in range(n_cols)) % bls.CURVE_ORDER
        attr = matrix.rho[i]
        if attr not in t1_map:
            raise KeyError(f"no public key for attribute {attr!r} in policy")
        r_i = bls.rand_scalar()
        # C_i = ga1^{lam} * T1_attr^{-r_i}
        term = bls.p1_mul(t1_map[attr], (-r_i) % bls.CURVE_ORDER)
        Ci.append(bls.p1_add(bls.p1_mul(gp.ga1, lam), term))
        Di.append(bls.g1_mul(r_i))

    return Ciphertext(policy=policy, Ct=Ct, C0=C0, Ci=Ci, Di=Di,
                      rho=matrix.rho, rows=matrix.rows, cols=matrix.cols)


def decrypt_key(ct: Ciphertext, uk: UserKey):
    """Recover the GT message key, or return ``None`` if ``uk`` lacks the policy.

    Uses the LSSS reconstruction coefficients over the user's attributes.
    """
    matrix = lsss.LsssMatrix(rows=ct.rows, rho=ct.rho, cols=ct.cols)
    coeffs = lsss.reconstruction_coefficients(matrix, uk.attributes)
    if coeffs is None:
        return None

    one = bls.pair(bls.G1_GEN, bls.G2_GEN) ** 0
    B = one
    for i, omega in coeffs.items():
        attr = ct.rho[i]
        if attr not in uk.Kx:
            return None
        # e(C_i, L) * e(D_i, K_attr)
        term = bls.pair(ct.Ci[i], uk.L) * bls.pair(ct.Di[i], uk.Kx[attr])
        B = B * (term ** (omega % bls.CURVE_ORDER))

    A = bls.pair(ct.C0, uk.K)
    kappa = ct.Ct * (B / A)
    return kappa
