"""Correctness tests for the ABSA module.

Reproduces the paper's running example: patient *Annie Foster* (GID) holds three
attributes, each issued by a different authority:

    driver_license -> DMV
    insurance_id   -> Blue Cross (insurance company)
    patient_id     -> Mercy Hospital

A regular doctor authenticates her with a 1-of-3 threshold; an insurance
researcher requires the full 3-of-3 threshold.
"""
import pytest

from ehr.absa import absa


@pytest.fixture
def annie():
    """Set up authorities, extract Annie's keys, and pre-sign a challenge."""
    ip = absa.initial_setup()
    gid = "GID:Annie-Foster:1"
    authorities = {
        "driver_license": absa.AttributeAuthority.setup("DMV", "driver_license"),
        "insurance_id": absa.AttributeAuthority.setup("BlueCross", "insurance_id"),
        "patient_id": absa.AttributeAuthority.setup("MercyHospital", "patient_id"),
    }
    keys = {}
    for attr, auth in authorities.items():
        sk = auth.extract(gid)
        keys[attr] = absa.SigningKey(
            gid=gid, attribute=attr, authority_name=auth.name,
            sk=sk, vk=auth.participant_vk(gid),
        )
    challenge = b"access-request-nonce:doctor#102->patient#205:2026-07-18"
    sigs = {attr: absa.sign(challenge, k) for attr, k in keys.items()}
    return {"ip": ip, "gid": gid, "auth": authorities, "keys": keys,
            "challenge": challenge, "sigs": sigs}


def test_single_attribute_verifies(annie):
    attr = "patient_id"
    sig, vk = annie["sigs"][attr], annie["keys"][attr].vk
    s_agg = absa.aggregate_signatures([sig], [vk])
    v_agg = absa.aggregate_verification_keys([vk])
    assert absa.verify(annie["challenge"], s_agg, v_agg)


def test_full_aggregate_verifies(annie):
    attrs = list(annie["sigs"])
    sigs = [annie["sigs"][a] for a in attrs]
    vks = [annie["keys"][a].vk for a in attrs]
    s_agg = absa.aggregate_signatures(sigs, vks)
    v_agg = absa.aggregate_verification_keys(vks)
    assert absa.verify(annie["challenge"], s_agg, v_agg)


def test_doctor_threshold_1_of_3(annie):
    """Doctor needs any 1 of the 3 attributes."""
    attr = "patient_id"
    res = absa.verify_threshold(
        annie["challenge"], [annie["sigs"][attr]], [annie["keys"][attr].vk], t=1
    )
    assert res.accepted and res.signature_valid
    assert res.verified_count == 1 and res.threshold == 1


def test_researcher_threshold_3_of_3(annie):
    """Insurance researcher needs all 3 attributes."""
    attrs = list(annie["sigs"])
    sigs = [annie["sigs"][a] for a in attrs]
    vks = [annie["keys"][a].vk for a in attrs]
    res = absa.verify_threshold(annie["challenge"], sigs, vks, t=3)
    assert res.accepted and res.signature_valid


def test_threshold_not_met_is_rejected(annie):
    """Only 2 attributes presented but policy requires 3 -> reject."""
    attrs = ["driver_license", "insurance_id"]
    sigs = [annie["sigs"][a] for a in attrs]
    vks = [annie["keys"][a].vk for a in attrs]
    res = absa.verify_threshold(annie["challenge"], sigs, vks, t=3)
    assert res.signature_valid is True   # the signatures themselves are valid
    assert res.accepted is False         # but the threshold gate fails


def test_forged_signature_rejected(annie):
    """A signature from an unrelated key must not verify against Annie's VK."""
    forger = absa.AttributeAuthority.setup("EvilCorp", "patient_id")
    fake_sk = forger.extract("GID:Attacker:9")
    fake_key = absa.SigningKey("GID:Attacker:9", "patient_id", "EvilCorp",
                               fake_sk, forger.participant_vk("GID:Attacker:9"))
    forged = absa.sign(annie["challenge"], fake_key)
    # Aggregate the forged signature but claim it under Annie's real VK.
    real_vk = annie["keys"]["patient_id"].vk
    s_agg = absa.aggregate_signatures([forged], [real_vk])
    v_agg = absa.aggregate_verification_keys([real_vk])
    assert not absa.verify(annie["challenge"], s_agg, v_agg)


def test_wrong_message_rejected(annie):
    """A valid aggregate must not verify against a different challenge."""
    attr = "driver_license"
    sig, vk = annie["sigs"][attr], annie["keys"][attr].vk
    s_agg = absa.aggregate_signatures([sig], [vk])
    v_agg = absa.aggregate_verification_keys([vk])
    assert not absa.verify(b"a-different-challenge", s_agg, v_agg)


def test_tampered_aggregate_rejected(annie):
    """Swapping in an extra unrelated key breaks the pairing balance."""
    attrs = ["driver_license", "insurance_id"]
    sigs = [annie["sigs"][a] for a in attrs]
    vks = [annie["keys"][a].vk for a in attrs]
    s_agg = absa.aggregate_signatures(sigs, vks)
    # Aggregate keys over a *different* set (include patient_id) -> mismatch.
    vks_wrong = vks + [annie["keys"]["patient_id"].vk]
    v_agg = absa.aggregate_verification_keys(vks_wrong)
    assert not absa.verify(annie["challenge"], s_agg, v_agg)
