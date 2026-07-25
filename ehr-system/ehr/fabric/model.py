"""
On-chain data model and XACML-style access-control logic.

This is the data recorded on the blockchain in the paper's architecture
(Guo et al., IEEE TNSM 2023, Sections IV-D, IV-E, Fig. 5):

* **EHR address record** -- the patient's EHR *address* (an IPFS CID) plus its
  access policy.  The EHR data itself is never on-chain.
* **ACL rule** -- an XACML-inspired rule (subject, operation, object,
  condition, action) such as the paper's ``Rule1``.
* **Access event** -- an immutable log entry recording every authentication /
  access-control decision (Fig. 9), giving traceability and provenance.

The ACL evaluation here is deterministic and side-effect free so it can run
*identically* inside the Go chaincode (``chaincode/ehr``) and inside the local
Python ledger (``ledger.py``).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional


READ, WRITE, UPDATE = "READ", "WRITE", "UPDATE"
ALLOW, DENY = "ALLOW", "DENY"


@dataclass
class EHRRecord:
    """A patient's on-chain EHR address entry."""

    ehr_id: str
    patient_gid: str
    cid: str                       # off-chain IPFS address of the encrypted EHR
    policy: str                    # MA-ABE access policy string
    created: float = field(default_factory=time.time)


@dataclass
class ACLRule:
    """An XACML-style access-control rule (cf. paper ``Rule1``).

    ``condition`` is a list of required (subject-attribute) predicates expressed
    as ``key op value`` triples evaluated against the requester's presented
    attributes, e.g. ``("role", "==", "Doctor")`` or
    ``("threshold_met", "==", "true")``.
    """

    rule_id: str
    description: str
    subject: str                   # e.g. "Mercy.Doctor#102" or a role pattern
    operation: str                 # READ | WRITE | UPDATE
    object_id: str                 # ehr_id the rule applies to (or "*")
    conditions: List[tuple]        # list of (key, op, value)
    action: str                    # ALLOW | DENY


@dataclass
class Consent:
    """A patient's explicit, revocable authorization for one requester.

    Access is **completely consent-based**: even a requester who satisfies the
    ABSA threshold and every ACL rule is denied unless the data owner (the
    patient) has an active ``Consent`` on record for this exact
    ``(ehr_id, requester, operation)``.  Only the data owner may grant or revoke
    it, and it may carry an expiry.
    """

    ehr_id: str
    requester: str
    operation: str
    granter_gid: str               # must equal the EHR's patient_gid
    granted: bool                  # False once revoked
    expires_at: float = 0.0        # unix seconds; 0 = no expiry
    updated: float = field(default_factory=time.time)


@dataclass
class AccessEvent:
    """An immutable access-control log entry (Fig. 9 'Historian Record')."""

    event_id: str
    timestamp: float
    requester: str
    ehr_id: str
    operation: str
    decision: str                  # ALLOW | DENY
    absa_verified: bool
    reason: str
    cid: Optional[str] = None      # returned only when ALLOW


# ---------------------------------------------------------------------------
# Consent gate (patient-controlled, mandatory)
# ---------------------------------------------------------------------------
def consent_status(consent: Optional["Consent"], now: float) -> tuple[bool, str]:
    """Return ``(active, reason)`` for a consent record.

    The mandatory first gate of access control: a request is denied outright
    unless this returns ``(True, ...)``.
    """
    if consent is None:
        return False, "no patient consent on record"
    if not consent.granted:
        return False, "patient consent revoked"
    if consent.expires_at and now >= consent.expires_at:
        return False, "patient consent expired"
    return True, "patient consent active"


# ---------------------------------------------------------------------------
# Deterministic ACL evaluation
# ---------------------------------------------------------------------------
def _eval_condition(cond: tuple, ctx: Dict[str, str]) -> bool:
    key, op, value = cond
    actual = ctx.get(key)
    if actual is None:
        return False
    if op == "==":
        return str(actual) == str(value)
    if op == "!=":
        return str(actual) != str(value)
    if op in (">=", "<=", ">", "<"):
        try:
            a, b = float(actual), float(value)
        except ValueError:
            return False
        return {">=": a >= b, "<=": a <= b, ">": a > b, "<": a < b}[op]
    return False


def evaluate_acl(
    rules: List[ACLRule],
    ehr_id: str,
    operation: str,
    request_ctx: Dict[str, str],
) -> tuple[str, str]:
    """Evaluate the applicable ACL rules for a request.

    Returns ``(decision, reason)``.  A rule applies when its ``object_id``
    matches (or is ``*``) and its ``operation`` matches.  An explicit ``DENY``
    wins over an ``ALLOW``; if no rule allows, the default is ``DENY``.
    ``request_ctx`` carries the requester's attributes plus derived facts such
    as ``threshold_met`` from the off-chain ABSA verification.
    """
    applicable = [
        r for r in rules
        if r.operation == operation and r.object_id in (ehr_id, "*")
    ]
    if not applicable:
        return DENY, "no applicable ACL rule"

    allowed_by = None
    for r in applicable:
        if all(_eval_condition(c, request_ctx) for c in r.conditions):
            if r.action == DENY:
                return DENY, f"explicit DENY by {r.rule_id}"
            allowed_by = r.rule_id
    if allowed_by:
        return ALLOW, f"allowed by {allowed_by}"
    return DENY, "no rule conditions satisfied"
