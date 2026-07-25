"""Tests for the Ursa-backed ABSA (exact paper stack).

Skipped automatically if the Rust shim binary has not been built
(``cd .tools/ursa-absa && cargo build --release``).
"""
import pytest

from ehr.absa import ursa_absa

pytestmark = pytest.mark.skipif(
    not ursa_absa.available(),
    reason="Ursa shim not built (.tools/ursa-absa/target/release/ursa_absa)",
)


@pytest.fixture(scope="module")
def ursa():
    return ursa_absa.UrsaABSA()


@pytest.fixture
def annie(ursa):
    gid = "GID:Annie-Foster:1"
    attrs = ["driver_license", "insurance_id", "patient_id"]
    keys = {a: ursa.extract(gid, a) for a in attrs}
    challenge = b"access-request-nonce:doctor#102"
    sigs = {a: ursa.sign(challenge, k) for a, k in keys.items()}
    return {"gid": gid, "keys": keys, "sigs": sigs, "challenge": challenge}


def test_single_signature_verifies(ursa, annie):
    k = annie["keys"]["patient_id"]
    assert ursa.verify(annie["challenge"], annie["sigs"]["patient_id"], k.vk)


def test_doctor_threshold_1_of_3(ursa, annie):
    res = ursa.verify_threshold(
        annie["challenge"], [annie["sigs"]["patient_id"]],
        [annie["keys"]["patient_id"].vk], t=1)
    assert res.accepted and res.signature_valid


def test_researcher_threshold_3_of_3(ursa, annie):
    attrs = list(annie["sigs"])
    sigs = [annie["sigs"][a] for a in attrs]
    vks = [annie["keys"][a].vk for a in attrs]
    res = ursa.verify_threshold(annie["challenge"], sigs, vks, t=3)
    assert res.accepted and res.signature_valid


def test_threshold_not_met_rejected(ursa, annie):
    attrs = ["driver_license", "insurance_id"]
    sigs = [annie["sigs"][a] for a in attrs]
    vks = [annie["keys"][a].vk for a in attrs]
    res = ursa.verify_threshold(annie["challenge"], sigs, vks, t=3)
    assert res.signature_valid is True
    assert res.accepted is False


def test_wrong_message_rejected(ursa, annie):
    k = annie["keys"]["driver_license"]
    assert not ursa.verify(b"different-challenge",
                           annie["sigs"]["driver_license"], k.vk)


def test_deterministic_keys_per_gid_attr(ursa):
    """Extract is deterministic (seed = H(gid|attr)), so keys are stable."""
    k1 = ursa.extract("GID:Bob", "patient_id")
    k2 = ursa.extract("GID:Bob", "patient_id")
    assert k1.vk == k2.vk
    assert ursa.extract("GID:Bob", "insurance_id").vk != k1.vk
