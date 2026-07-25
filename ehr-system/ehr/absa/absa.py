"""
ABSA -- Attribute-Based Signature Aggregation.

This module implements the paper's novel multi-authority ABSA scheme
(Guo et al., "A Hybrid Blockchain-Edge Architecture for EHR Management",
IEEE TNSM 2023, Section IV-B and V-A) on top of BLS12-381.

Idea
----
A patient (data owner) with global identity ``GID`` holds several attributes
(e.g. ``driver_license``, ``insurance_id``, ``patient_id``), each attested by a
*different* attribute authority.  To authenticate anonymously the patient
produces one BLS signature per attribute and the scheme aggregates them into a
single short multi-signature ``sigma_A``.  A verifier checks the aggregate
against an aggregated verification key ``VK_agg`` with a single pairing
equation, and enforces a ``(t, n)`` threshold policy (any ``t`` of the ``n``
attributes suffice) -- e.g. a doctor needs 1-of-3, an insurance researcher
needs 3-of-3.

Key equations (paper eqs. 5-6)
------------------------------
    sigma_i = H0(m) ^ sk_i                      (individual signature, in G2)
    VK_i    = g1 ^ sk_i                          (verification key,      in G1)
    sigma_A = PROD_{i in S} sigma_i ^ c_i        (aggregate signature)
    VK_agg  = PROD_{i in S} VK_i   ^ c_i         (aggregate verify key)
    accept iff  e(g1, sigma_A) == e(VK_agg, H0(m))   and  |S| >= t

The per-attribute coefficients ``c_i`` are derived by hashing the full set of
verification keys (H1) -- this is the "public key aggregation" that makes the
scheme resistant to rogue-key attacks.  They may alternatively be Lagrange
coefficients to realise the threshold construction of eqs. (1)-(6); the
verification equation holds for *any* fixed coefficient set as long as the
signature and key sides use the same one.

Correctness
-----------
    e(g1, sigma_A) = e(g1, PROD H0(m)^{c_i sk_i}) = PROD e(g1, H0(m))^{c_i sk_i}
                   = PROD e(g1^{c_i sk_i}, H0(m)) = e(PROD VK_i^{c_i}, H0(m))
                   = e(VK_agg, H0(m)).                                       QED
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Sequence

from ehr.common import bls


# ---------------------------------------------------------------------------
# Public parameters  (paper: Initial Setup(lambda) -> IP)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class PublicParams:
    """System-wide public parameters ``IP`` returned by Initial Setup."""

    curve_order: int
    scheme: str = "ABSA-BLS12-381"


def initial_setup() -> PublicParams:
    """Initial Setup(lambda) -> IP.

    Fixes the bilinear group, generators and hash functions.  Here the group is
    the fixed BLS12-381 curve, so the public parameters are trivial but we keep
    the API to mirror the paper.
    """
    return PublicParams(curve_order=bls.CURVE_ORDER)


# ---------------------------------------------------------------------------
# Attribute Authority  (paper: Authority Setup, Extract)
# ---------------------------------------------------------------------------
@dataclass
class AttributeAuthority:
    """An attribute authority that attests a single attribute type.

    Holds a master signing key ``SIK`` (secret scalar) and publishes the
    verification key ``VK = g1^SIK``.  It can *extract* a per-participant,
    per-attribute signing scalar bound to the participant's ``GID``.
    """

    name: str                      # e.g. "DMV", "BlueCross", "MercyHospital"
    attribute: str                 # e.g. "driver_license"
    sik: int = field(default_factory=bls.rand_scalar)  # master signing key

    @property
    def vk(self):
        """Authority public verification key VK = g1^SIK (a G1 point)."""
        return bls.g1_mul(self.sik)

    # --- Authority Setup(IP, AT_i) -> SIK_i, VK_i ---------------------------
    @classmethod
    def setup(cls, name: str, attribute: str) -> "AttributeAuthority":
        return cls(name=name, attribute=attribute)

    # --- Extract(IP, GID, AT_i, SIK_i) -> SK_{i,GID} -----------------------
    def extract(self, gid: str) -> int:
        """Issue the participant's private signing scalar for this attribute.

        ``sk_{i,GID} = SIK_i * H1(GID || attribute)  (mod r)``.  Only the
        authority (which knows ``SIK_i``) can compute this, yet anyone can
        recompute the matching public key via :meth:`participant_vk`, because
        ``g1^{sk_{i,GID}} = VK_i ^ H1(GID || attribute)``.
        """
        binder = bls.hash_to_scalar(gid.encode(), self.attribute.encode())
        return (self.sik * binder) % bls.CURVE_ORDER

    def participant_vk(self, gid: str):
        """Public per-participant verification key VK_{i,GID} (a G1 point).

        Derivable by anyone from the authority's public ``VK`` and the public
        ``GID``: ``VK_{i,GID} = VK ^ H1(GID || attribute)``.
        """
        binder = bls.hash_to_scalar(gid.encode(), self.attribute.encode())
        return bls.p1_mul(self.vk, binder)


# ---------------------------------------------------------------------------
# Signing key bundle held by a participant (patient)
# ---------------------------------------------------------------------------
@dataclass
class SigningKey:
    """A participant's signing material for one attribute."""

    gid: str
    attribute: str
    authority_name: str
    sk: int                 # private signing scalar sk_{i,GID}
    vk: object              # public per-participant verification key (G1 point)


# ---------------------------------------------------------------------------
# Core ABSA operations
# ---------------------------------------------------------------------------
def sign(message: bytes, key: SigningKey):
    """Sign(H(A_i), IP, SK_{i,GID}) -> sigma_i.

    Returns the individual BLS signature ``sigma_i = H0(message)^{sk}`` in G2.
    """
    return bls.p2_mul(bls.hash_to_G2(message), key.sk)


def _agg_coefficients(vks: Sequence) -> List[int]:
    """Rogue-key-resistant aggregation coefficients ``c_i = H1(i, VK_1..VK_n)``.

    Every coefficient is bound to the *entire* ordered set of verification
    keys, so an attacker cannot choose a key after seeing the others.
    """
    serialized = b"|".join(bls.point1_to_hex(v).encode() for v in vks)
    return [
        bls.hash_to_scalar(i.to_bytes(4, "big"), serialized)
        for i in range(len(vks))
    ]


def aggregate_signatures(sigmas: Sequence, vks: Sequence, coeffs=None):
    """Signature Aggregation (sigma_1..sigma_t) -> sigma_A.

    ``sigma_A = PROD sigma_i ^ c_i``.  If ``coeffs`` is omitted the
    rogue-key-resistant H1 coefficients over ``vks`` are used.
    """
    if coeffs is None:
        coeffs = _agg_coefficients(vks)
    return bls.p2_sum(bls.p2_mul(s, c) for s, c in zip(sigmas, coeffs))


def aggregate_verification_keys(vks: Sequence, coeffs=None):
    """Verification Key Aggregation (VK_1..VK_t) -> VK_agg.

    ``VK_agg = PROD VK_i ^ c_i`` using the *same* coefficients as the signature
    aggregation, so the pairing check balances.
    """
    if coeffs is None:
        coeffs = _agg_coefficients(vks)
    return bls.p1_sum(bls.p1_mul(v, c) for v, c in zip(vks, coeffs))


def verify(message: bytes, sigma_A, vk_agg) -> bool:
    """Verify(H(A), IP, sigma_A, VK_agg) -> {0, 1}.

    Checks the single pairing equation  e(g1, sigma_A) == e(VK_agg, H0(m)).
    """
    hm = bls.hash_to_G2(message)
    return bls.pair_eq(bls.G1_GEN, sigma_A, vk_agg, hm)


# ---------------------------------------------------------------------------
# (t, n) threshold verification  (paper Fig. 3: t-of-n threshold scheme)
# ---------------------------------------------------------------------------
@dataclass
class ThresholdResult:
    accepted: bool
    verified_count: int
    threshold: int
    total: int
    signature_valid: bool

    def __bool__(self) -> bool:  # allow "if result:"
        return self.accepted


def verify_threshold(
    message: bytes,
    sigmas: Sequence,
    vks: Sequence,
    t: int,
) -> ThresholdResult:
    """Aggregate a presented subset ``S`` and accept iff the multi-signature is
    valid *and* ``|S| >= t``.

    This is the ``(t, n)`` threshold gate from the paper: a doctor may satisfy
    ``t = 1`` while an insurance researcher must satisfy ``t = n``.  ``sigmas``
    and ``vks`` must be aligned (same order, same subset of attributes).
    """
    n = len(sigmas)
    coeffs = _agg_coefficients(vks)
    sigma_A = aggregate_signatures(sigmas, vks, coeffs)
    vk_agg = aggregate_verification_keys(vks, coeffs)
    sig_ok = verify(message, sigma_A, vk_agg)
    accepted = sig_ok and n >= t
    return ThresholdResult(
        accepted=accepted,
        verified_count=n,
        threshold=t,
        total=n,
        signature_valid=sig_ok,
    )
