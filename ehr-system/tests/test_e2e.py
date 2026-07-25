"""End-to-end integration test of the full hybrid workflow (paper Fig. 6).

Exercises every layer together: MA-ABE encryption, IPFS storage, on-chain CID
registration, ABSA threshold authentication, ACL evaluation + access logging,
one-time URL resolution, and MA-ABE decryption.
"""
import pytest

from ehr.app.system import EHRSystem
from ehr.fabric import model as m


POLICY = "(Doctor or Nurse) and Floor in 2-5"
EHR = b'{"patient":"Annie","dx":"hypertension"}'


@pytest.fixture
def system():
    s = EHRSystem(ledger_backend="local")
    s.add_absa_authority("DMV", "driver_license")
    s.add_absa_authority("BlueCross", "insurance_id")
    s.add_absa_authority("MercyHospital", "patient_id")
    s.add_abe_authority("HospitalHR", ["Doctor", "Nurse", "Cardiologist"])
    s.add_abe_authority("Facilities", [f"Floor:{i}" for i in range(1, 8)])
    s.add_acl_rule(m.ACLRule(
        rule_id="Rule1", description="Mercy doctor READ",
        subject="Mercy.Doctor", operation=m.READ, object_id="ehr#205",
        conditions=[("role", "==", "Doctor"), ("organization", "==", "Mercy"),
                    ("threshold_met", "==", "true")],
        action=m.ALLOW,
    ))
    return s


@pytest.fixture
def patient(system):
    return system.register_patient(
        gid="GID:Annie", ehr_id="ehr#205", ehr_bytes=EHR, abe_policy=POLICY,
        absa_attributes=["driver_license", "insurance_id", "patient_id"],
    )


def test_authorized_doctor_full_flow(system, patient):
    doctor = system.register_data_user(
        "GID:Charlie", "Mercy.Doctor#102", ["Doctor", "Floor:4"],
        {"role": "Doctor", "organization": "Mercy"})
    system.grant_consent(patient, doctor)          # patient must consent first
    res = system.request_access(doctor, patient, ["patient_id"], threshold=1)
    assert res.event.decision == m.ALLOW
    assert res.threshold_result.accepted
    assert res.one_time_url is not None
    assert res.plaintext == EHR


def test_denied_by_acl_still_logged(system, patient):
    intruder = system.register_data_user(
        "GID:Mallory", "Other.Doctor#66", ["Doctor", "Floor:6"],
        {"role": "Doctor", "organization": "OtherHospital"})
    system.grant_consent(patient, intruder)        # consent given; ACL still denies
    res = system.request_access(intruder, patient, ["patient_id"], threshold=1)
    assert res.event.decision == m.DENY
    assert res.plaintext is None
    # even a denied attempt is recorded on-chain
    assert any(e.requester == "Other.Doctor#66"
               for e in system.ledger.get_access_log("ehr#205"))


def test_threshold_not_met_denies_before_acl(system, patient):
    """A doctor presenting too few attributes for a 3-of-3 policy is rejected."""
    doctor = system.register_data_user(
        "GID:Charlie", "Mercy.Doctor#102", ["Doctor", "Floor:4"],
        {"role": "Doctor", "organization": "Mercy"})
    res = system.request_access(doctor, patient, ["patient_id"], threshold=3)
    assert res.threshold_result.accepted is False
    assert res.event.decision == m.DENY
    assert "ABSA" in res.event.reason


def test_authorized_but_wrong_abe_attributes_cannot_decrypt(system, patient):
    """ACL may ALLOW, but if the user's ABE attributes miss the policy the
    payload stays encrypted (defense in depth: on-chain + cryptographic)."""
    # Doctor on floor 6: satisfies ACL Rule1 (role/org) but not the ABE policy.
    system.add_acl_rule(m.ACLRule(
        rule_id="RuleLoose", description="any Mercy doctor",
        subject="Mercy.Doctor", operation=m.READ, object_id="ehr#205",
        conditions=[("role", "==", "Doctor"), ("organization", "==", "Mercy"),
                    ("threshold_met", "==", "true")],
        action=m.ALLOW))
    doctor = system.register_data_user(
        "GID:Dave", "Mercy.Doctor#7", ["Doctor", "Floor:6"],
        {"role": "Doctor", "organization": "Mercy"})
    system.grant_consent(patient, doctor)
    res = system.request_access(doctor, patient, ["patient_id"], threshold=1)
    assert res.event.decision == m.ALLOW      # passes consent + ACL
    assert res.plaintext is None              # but cannot MA-ABE-decrypt
