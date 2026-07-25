"""
Ledger abstraction + a local hash-chained implementation.

The rest of the system talks to a small ``Ledger`` interface so the *same*
application code (Phase 4 workflow, tests, benchmarks) runs against either:

* :class:`LocalLedger` -- an in-process, append-only, hash-chained ledger that
  reproduces the chaincode's behaviour (used by default and in CI/tests), or
* :class:`ehr.fabric.fabric_driver.FabricLedger` -- the real Hyperledger Fabric
  network driven through the ``peer`` CLI (the paper's exact stack).

Both enforce the identical ACL + access-log semantics from :mod:`ehr.fabric.model`.
"""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import asdict
from typing import Dict, List, Optional, Protocol

from ehr.fabric import model as m


class Ledger(Protocol):
    """Minimal interface implemented by both backends."""

    def register_ehr(self, ehr_id: str, patient_gid: str, cid: str,
                     policy: str) -> None: ...

    def add_acl_rule(self, rule: m.ACLRule) -> None: ...

    def grant_consent(self, ehr_id: str, requester: str, operation: str,
                      granter_gid: str, expires_at: float = 0.0) -> m.Consent: ...

    def revoke_consent(self, ehr_id: str, requester: str, operation: str,
                       granter_gid: str) -> m.Consent: ...

    def get_consent(self, ehr_id: str, requester: str,
                    operation: str) -> Optional[m.Consent]: ...

    def request_access(self, requester: str, ehr_id: str, operation: str,
                       absa_verified: bool,
                       request_ctx: Dict[str, str]) -> m.AccessEvent: ...

    def get_ehr(self, ehr_id: str) -> Optional[m.EHRRecord]: ...

    def get_access_log(self, ehr_id: Optional[str] = None) -> List[m.AccessEvent]: ...


# ---------------------------------------------------------------------------
# Local hash-chained ledger
# ---------------------------------------------------------------------------
class Block:
    def __init__(self, index: int, prev_hash: str, payload: dict):
        self.index = index
        self.prev_hash = prev_hash
        self.timestamp = time.time()
        self.payload = payload
        self.hash = self._compute_hash()

    def _compute_hash(self) -> str:
        body = json.dumps(
            {"i": self.index, "prev": self.prev_hash, "p": self.payload},
            sort_keys=True, separators=(",", ":"),
        ).encode()
        return hashlib.sha256(body).hexdigest()


class LocalLedger:
    """Append-only, hash-chained ledger mirroring the EHR chaincode."""

    def __init__(self):
        self.chain: List[Block] = [Block(0, "0" * 64, {"type": "genesis"})]
        self._ehrs: Dict[str, m.EHRRecord] = {}
        self._rules: List[m.ACLRule] = []
        self._events: List[m.AccessEvent] = []
        # consent registry keyed by (ehr_id, requester, operation)
        self._consents: Dict[tuple, m.Consent] = {}

    # --- block plumbing ----------------------------------------------------
    def _append(self, payload: dict) -> Block:
        blk = Block(len(self.chain), self.chain[-1].hash, payload)
        self.chain.append(blk)
        return blk

    def verify_chain(self) -> bool:
        for i in range(1, len(self.chain)):
            if self.chain[i].prev_hash != self.chain[i - 1].hash:
                return False
            if self.chain[i].hash != self.chain[i]._compute_hash():
                return False
        return True

    # --- transactions ------------------------------------------------------
    def register_ehr(self, ehr_id, patient_gid, cid, policy) -> None:
        rec = m.EHRRecord(ehr_id=ehr_id, patient_gid=patient_gid,
                          cid=cid, policy=policy)
        self._ehrs[ehr_id] = rec
        self._append({"type": "register_ehr", "record": asdict(rec)})

    def add_acl_rule(self, rule: m.ACLRule) -> None:
        self._rules.append(rule)
        self._append({"type": "acl_rule", "rule": asdict(rule)})

    # --- patient consent (owner-controlled) --------------------------------
    def _assert_owner(self, ehr_id: str, granter_gid: str) -> m.EHRRecord:
        rec = self._ehrs.get(ehr_id)
        if rec is None:
            raise ValueError(f"unknown EHR id {ehr_id!r}")
        if granter_gid != rec.patient_gid:
            raise PermissionError(
                "only the data owner (patient) may grant/revoke consent")
        return rec

    def grant_consent(self, ehr_id, requester, operation, granter_gid,
                      expires_at: float = 0.0) -> m.Consent:
        self._assert_owner(ehr_id, granter_gid)
        c = m.Consent(ehr_id=ehr_id, requester=requester, operation=operation,
                      granter_gid=granter_gid, granted=True,
                      expires_at=expires_at, updated=time.time())
        self._consents[(ehr_id, requester, operation)] = c
        self._append({"type": "consent_grant", "consent": asdict(c)})
        return c

    def revoke_consent(self, ehr_id, requester, operation, granter_gid) -> m.Consent:
        self._assert_owner(ehr_id, granter_gid)
        c = m.Consent(ehr_id=ehr_id, requester=requester, operation=operation,
                      granter_gid=granter_gid, granted=False, updated=time.time())
        self._consents[(ehr_id, requester, operation)] = c
        self._append({"type": "consent_revoke", "consent": asdict(c)})
        return c

    def get_consent(self, ehr_id, requester, operation) -> Optional[m.Consent]:
        return self._consents.get((ehr_id, requester, operation))

    def request_access(self, requester, ehr_id, operation, absa_verified,
                       request_ctx) -> m.AccessEvent:
        rec = self._ehrs.get(ehr_id)
        ctx = dict(request_ctx)
        ctx["threshold_met"] = "true" if absa_verified else "false"

        if rec is None:
            decision, reason = m.DENY, "unknown EHR id"
        elif not absa_verified:
            decision, reason = m.DENY, "ABSA verification failed"
        else:
            # Mandatory patient-consent gate BEFORE any ACL evaluation.
            consent = self._consents.get((ehr_id, requester, operation))
            ok, creason = m.consent_status(consent, time.time())
            if not ok:
                decision, reason = m.DENY, creason
            else:
                decision, reason = m.evaluate_acl(self._rules, ehr_id, operation, ctx)

        event = m.AccessEvent(
            event_id=str(uuid.uuid4()),
            timestamp=time.time(),
            requester=requester,
            ehr_id=ehr_id,
            operation=operation,
            decision=decision,
            absa_verified=absa_verified,
            reason=reason,
            cid=(rec.cid if (decision == m.ALLOW and rec) else None),
        )
        self._events.append(event)
        self._append({"type": "access_event", "event": asdict(event)})
        return event

    # --- queries -----------------------------------------------------------
    def get_ehr(self, ehr_id) -> Optional[m.EHRRecord]:
        return self._ehrs.get(ehr_id)

    def get_access_log(self, ehr_id=None) -> List[m.AccessEvent]:
        if ehr_id is None:
            return list(self._events)
        return [e for e in self._events if e.ehr_id == ehr_id]
