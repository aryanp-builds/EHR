"""
EHRSystem -- the end-to-end orchestrator wiring every module together.

This realises the hybrid blockchain-edge workflow of the paper (Guo et al.,
IEEE TNSM 2023, Fig. 6):

  1. Attribute authorities set up ABSA keys (patient attributes) and MA-ABE keys
     (data-user role/floor attributes).
  2. A patient encrypts their EHR with MA-ABE under an access policy, stores the
     ciphertext off-chain on IPFS, registers the CID on the blockchain, and
     ABSA-signs their attribute values.
  3. A data user (doctor) sends an access request.  The verifier checks the
     patient's ABSA signatures against a (t, n) threshold; the chaincode then
     evaluates the ACL, records an immutable access event, and returns a
     one-time URL to the CID.
  4. The doctor resolves the URL, fetches the ciphertext from IPFS, and decrypts
     it with their MA-ABE key.
  5. Optionally, an insurance company runs a Paillier claim check on encrypted
     values without decrypting them.

The whole flow is backend-agnostic: pass ``ledger_backend="local"`` (default) or
``"fabric"`` for the real Hyperledger Fabric network.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from ehr.absa import absa
from ehr.absa.backends import get_absa
from ehr.abe.backends import get_abe
from ehr.abe import cpabe
from ehr.fabric import get_ledger, model as m
from ehr.storage.ipfs import IpfsStore
from ehr.storage.onetime_url import OneTimeUrlService


@dataclass
class Patient:
    gid: str
    ehr_id: str
    absa_keys: Dict[str, absa.SigningKey]          # attribute -> signing key
    absa_sigs: Dict[str, object]                   # attribute -> signature
    challenge: bytes


@dataclass
class DataUser:
    gid: str
    label: str                                     # e.g. "Mercy.Doctor#102"
    abe_key: cpabe.UserKey
    request_ctx: Dict[str, str]                    # role/org attrs for ACL


@dataclass
class AccessResult:
    event: m.AccessEvent
    threshold_result: Optional[absa.ThresholdResult]
    one_time_url: Optional[str]
    plaintext: Optional[bytes]
    steps: List[str] = field(default_factory=list)


class EHRSystem:
    def __init__(self, ledger_backend: str = "local",
                 ipfs: Optional[IpfsStore] = None,
                 absa_backend: str = "python", abe_backend: str = "python"):
        # ABSA backend: "python" (py_ecc) or "ursa"/"auto" (real Hyperledger Ursa)
        self.absa = get_absa(absa_backend)
        # MA-ABE backend: "python" (py_ecc CP-ABE) or "openabe"/"auto" (real OpenABE)
        self.maabe = get_abe(abe_backend)
        # off-chain + on-chain
        self.ipfs = ipfs or IpfsStore()
        self.urls = OneTimeUrlService()
        self.ledger = get_ledger(ledger_backend)
        self.backend = ledger_backend

    # --- setup -------------------------------------------------------------
    def add_absa_authority(self, name: str, attribute: str) -> None:
        self.absa.add_authority(name, attribute)

    def add_abe_authority(self, name: str, attributes: Sequence[str]) -> None:
        self.maabe.add_authority(name, list(attributes))

    def add_acl_rule(self, rule: m.ACLRule) -> None:
        self.ledger.add_acl_rule(rule)

    # --- patient consent (the data owner authorizes a specific requester) ---
    def grant_consent(self, patient: "Patient", user: "DataUser",
                      operation: str = m.READ, expires_at: float = 0.0):
        """Patient explicitly consents to ``user`` accessing their EHR."""
        return self.ledger.grant_consent(patient.ehr_id, user.label, operation,
                                         patient.gid, expires_at)

    def revoke_consent(self, patient: "Patient", user: "DataUser",
                       operation: str = m.READ):
        """Patient withdraws a previously granted consent."""
        return self.ledger.revoke_consent(patient.ehr_id, user.label, operation,
                                          patient.gid)

    # --- patient onboarding (encrypt + store + register + sign) -----------
    def register_patient(self, gid: str, ehr_id: str, ehr_bytes: bytes,
                         abe_policy: str,
                         absa_attributes: Sequence[str]) -> Patient:
        # (a) encrypt EHR with MA-ABE and store off-chain on IPFS
        enc = self.maabe.encrypt(abe_policy, ehr_bytes)
        blob = _serialize_encrypted(enc)
        cid = self.ipfs.add_bytes(blob)

        # (b) register the EHR address + policy on-chain
        self.ledger.register_ehr(ehr_id, gid, cid, abe_policy)

        # (c) ABSA: extract signing keys and sign a stable auth challenge
        challenge = f"absa-auth|{gid}|{ehr_id}".encode()
        keys, sigs = {}, {}
        for attr in absa_attributes:
            key = self.absa.extract(gid, attr)
            keys[attr] = key
            sigs[attr] = self.absa.sign(challenge, key)
        return Patient(gid=gid, ehr_id=ehr_id, absa_keys=keys,
                       absa_sigs=sigs, challenge=challenge)

    # --- data-user onboarding ---------------------------------------------
    def register_data_user(self, gid: str, label: str,
                           abe_attributes: Sequence[str],
                           request_ctx: Dict[str, str]) -> DataUser:
        key = self.maabe.keygen(gid, list(abe_attributes))
        return DataUser(gid=gid, label=label, abe_key=key, request_ctx=request_ctx)

    # --- the access request flow (Fig. 6) ---------------------------------
    def request_access(self, user: DataUser, patient: Patient,
                       presented_attributes: Sequence[str], threshold: int,
                       operation: str = m.READ) -> AccessResult:
        steps: List[str] = []

        # 1. ABSA verification of the patient's presented attribute signatures.
        sigs = [patient.absa_sigs[a] for a in presented_attributes]
        vks = [patient.absa_keys[a].vk for a in presented_attributes]
        tr = self.absa.verify_threshold(patient.challenge, sigs, vks, t=threshold)
        steps.append(
            f"ABSA: verified {tr.verified_count} attr signature(s), "
            f"threshold {threshold}-of-{len(patient.absa_keys)} -> "
            f"{'PASS' if tr.accepted else 'FAIL'}"
        )

        # 2. On-chain ACL check + immutable access-event log.
        event = self.ledger.request_access(
            requester=user.label, ehr_id=patient.ehr_id, operation=operation,
            absa_verified=tr.accepted, request_ctx=user.request_ctx,
        )
        steps.append(f"Chaincode: ACL decision {event.decision} ({event.reason}); "
                     f"event {event.event_id[:12]} logged on-chain")

        if event.decision != m.ALLOW:
            return AccessResult(event=event, threshold_result=tr,
                                one_time_url=None, plaintext=None, steps=steps)

        # 3. Issue a one-time URL to the CID; user resolves it (single use).
        url = self.urls.issue(event.cid)
        resolved_cid = self.urls.resolve(url)
        steps.append(f"Edge: issued one-time URL {url} -> CID {resolved_cid}")

        # 4. Fetch ciphertext from IPFS and MA-ABE-decrypt with the user's key.
        blob = self.ipfs.cat(resolved_cid)
        enc = _deserialize_encrypted(blob)
        plaintext = self.maabe.decrypt(enc, user.abe_key)
        steps.append("MA-ABE: decryption "
                     + ("succeeded" if plaintext is not None else "FAILED (attributes unsatisfied)"))

        return AccessResult(event=event, threshold_result=tr,
                            one_time_url=url, plaintext=plaintext, steps=steps)


# ---------------------------------------------------------------------------
# (de)serialization of the MA-ABE ciphertext for off-chain storage
# ---------------------------------------------------------------------------
def _serialize_encrypted(enc) -> bytes:
    import pickle
    return pickle.dumps(enc)


def _deserialize_encrypted(blob: bytes):
    import pickle
    return pickle.loads(blob)
