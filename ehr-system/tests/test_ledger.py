"""Tests for the local hash-chained ledger and its ACL semantics.

Reproduces the paper's ``Rule1`` (Section IV-D): only a Doctor from Mercy
Hospital whose ABSA threshold is met may READ patient #205's EHR.
"""
import pytest

from ehr.fabric import get_ledger, model as m


@pytest.fixture
def ledger():
    lg = get_ledger("local")
    lg.register_ehr("ehr#205", "GID:Annie", "bafyCID-encrypted",
                    "(Doctor or Nurse) and Floor in 2-5")
    # Rule1: Mercy doctor with verified ABSA threshold may READ.
    lg.add_acl_rule(m.ACLRule(
        rule_id="Rule1",
        description="Only doctor from Mercy Hospital can access EHR",
        subject="Mercy.Doctor",
        operation=m.READ,
        object_id="ehr#205",
        conditions=[("role", "==", "Doctor"),
                    ("organization", "==", "Mercy"),
                    ("threshold_met", "==", "true")],
        action=m.ALLOW,
    ))
    # Access is consent-based: the patient consents to the authorized doctor.
    lg.grant_consent("ehr#205", "Mercy.Doctor#102", m.READ, "GID:Annie")
    return lg


def test_authorized_doctor_allowed(ledger):
    ev = ledger.request_access(
        "Mercy.Doctor#102", "ehr#205", m.READ, absa_verified=True,
        request_ctx={"role": "Doctor", "organization": "Mercy"},
    )
    assert ev.decision == m.ALLOW
    assert ev.cid == "bafyCID-encrypted"     # CID returned on ALLOW


def test_absa_failure_denied(ledger):
    ev = ledger.request_access(
        "Mercy.Doctor#102", "ehr#205", m.READ, absa_verified=False,
        request_ctx={"role": "Doctor", "organization": "Mercy"},
    )
    assert ev.decision == m.DENY and ev.cid is None
    assert "ABSA" in ev.reason


def test_wrong_org_denied(ledger):
    ev = ledger.request_access(
        "Other.Doctor#5", "ehr#205", m.READ, absa_verified=True,
        request_ctx={"role": "Doctor", "organization": "OtherHospital"},
    )
    assert ev.decision == m.DENY


def test_wrong_role_denied(ledger):
    ev = ledger.request_access(
        "Mercy.Pathologist#9", "ehr#205", m.READ, absa_verified=True,
        request_ctx={"role": "Pathologist", "organization": "Mercy"},
    )
    assert ev.decision == m.DENY


def test_unknown_ehr_denied(ledger):
    ev = ledger.request_access(
        "Mercy.Doctor#102", "ehr#999", m.READ, absa_verified=True,
        request_ctx={"role": "Doctor", "organization": "Mercy"},
    )
    assert ev.decision == m.DENY


def test_access_log_is_recorded(ledger):
    ledger.request_access("Mercy.Doctor#102", "ehr#205", m.READ, True,
                          {"role": "Doctor", "organization": "Mercy"})
    ledger.request_access("Other.Doctor#5", "ehr#205", m.READ, True,
                          {"role": "Doctor", "organization": "Other"})
    log = ledger.get_access_log("ehr#205")
    assert len(log) == 2
    assert {e.decision for e in log} == {m.ALLOW, m.DENY}


def test_hash_chain_integrity(ledger):
    ledger.request_access("Mercy.Doctor#102", "ehr#205", m.READ, True,
                          {"role": "Doctor", "organization": "Mercy"})
    assert ledger.verify_chain() is True
    # Tamper with a block payload -> chain no longer verifies.
    ledger.chain[2].payload["type"] = "forged"
    assert ledger.verify_chain() is False
