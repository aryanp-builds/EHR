"""Tests for the patient-consent access-control gate.

Access is *completely consent-based*: even a fully authenticated requester who
satisfies every ACL rule is denied unless the data owner (patient) has an active
consent on record. Consent is owner-only, scoped per requester, expirable, and
revocable.
"""
import time

import pytest

from ehr.app.system import EHRSystem
from ehr.fabric import model as m

POLICY = "(Doctor or Nurse) and Floor in 2-5"
EHR = b'{"patient":"Annie","dx":"hypertension"}'


@pytest.fixture
def system():
    s = EHRSystem(ledger_backend="local")
    for name, attr in [("DMV", "driver_license"), ("BlueCross", "insurance_id"),
                       ("MercyHospital", "patient_id")]:
        s.add_absa_authority(name, attr)
    s.add_abe_authority("HospitalHR", ["Doctor", "Nurse", "Cardiologist"])
    s.add_abe_authority("Facilities", [f"Floor:{i}" for i in range(1, 8)])
    # A permissive ACL rule so the ONLY thing gating access is consent.
    s.add_acl_rule(m.ACLRule(
        rule_id="Rule1", description="Mercy doctor READ",
        subject="Mercy.Doctor", operation=m.READ, object_id="ehr#205",
        conditions=[("role", "==", "Doctor"), ("threshold_met", "==", "true")],
        action=m.ALLOW))
    return s


@pytest.fixture
def patient(system):
    return system.register_patient(
        gid="GID:Annie", ehr_id="ehr#205", ehr_bytes=EHR, abe_policy=POLICY,
        absa_attributes=["driver_license", "insurance_id", "patient_id"])


@pytest.fixture
def doctor(system):
    return system.register_data_user(
        "GID:Charlie", "Mercy.Doctor#102", ["Doctor", "Floor:4"],
        {"role": "Doctor", "organization": "Mercy"})


def test_denied_without_consent(system, patient, doctor):
    """Authenticated + ACL-satisfying, but no consent -> DENY."""
    res = system.request_access(doctor, patient, ["patient_id"], threshold=1)
    assert res.event.decision == m.DENY
    assert res.event.reason == "no patient consent on record"
    assert res.plaintext is None


def test_allowed_after_consent(system, patient, doctor):
    system.grant_consent(patient, doctor)
    res = system.request_access(doctor, patient, ["patient_id"], threshold=1)
    assert res.event.decision == m.ALLOW
    assert res.plaintext == EHR


def test_denied_after_revocation(system, patient, doctor):
    system.grant_consent(patient, doctor)
    assert system.request_access(doctor, patient, ["patient_id"], 1).event.decision == m.ALLOW
    system.revoke_consent(patient, doctor)
    res = system.request_access(doctor, patient, ["patient_id"], threshold=1)
    assert res.event.decision == m.DENY
    assert res.event.reason == "patient consent revoked"


def test_expired_consent_denied(system, patient, doctor):
    system.grant_consent(patient, doctor, expires_at=time.time() - 1)  # already expired
    res = system.request_access(doctor, patient, ["patient_id"], threshold=1)
    assert res.event.decision == m.DENY
    assert res.event.reason == "patient consent expired"


def test_consent_is_scoped_per_requester(system, patient, doctor):
    """Consenting to one requester does not authorize a different one."""
    other = system.register_data_user(
        "GID:Eve", "Mercy.Doctor#999", ["Doctor", "Floor:3"],
        {"role": "Doctor", "organization": "Mercy"})
    system.grant_consent(patient, doctor)                 # only the first doctor
    assert system.request_access(doctor, patient, ["patient_id"], 1).event.decision == m.ALLOW
    assert system.request_access(other, patient, ["patient_id"], 1).event.decision == m.DENY


def test_only_owner_can_grant(system, patient, doctor):
    """A non-owner GID cannot grant consent on the patient's EHR."""
    with pytest.raises(PermissionError):
        system.ledger.grant_consent("ehr#205", doctor.label, m.READ,
                                    "GID:Attacker")


def test_consent_recorded_on_chain(system, patient, doctor):
    c = system.grant_consent(patient, doctor)
    assert c.granted and c.granter_gid == "GID:Annie"
    stored = system.ledger.get_consent("ehr#205", "Mercy.Doctor#102", m.READ)
    assert stored is not None and stored.granted
    assert system.ledger.verify_chain()          # consent grant is in the hash-chain
