"""Tests for the OpenABE-backed MA-ABE (exact paper stack).

Skipped automatically if the OpenABE CLI tools have not been built.
"""
import pytest

from ehr.abe import openabe_abe

pytestmark = pytest.mark.skipif(
    not openabe_abe.available(),
    reason="OpenABE CLI not built (.tools/openabe/cli/oabe_*)",
)

POLICY = "(Doctor or Nurse) and Floor in 2-5"
EHR = b'{"patient":"Annie","dx":"hypertension","bp":"150/95"}'


@pytest.fixture(scope="module")
def abe():
    a = openabe_abe.OpenABE_CPABE()
    a.add_authority("HospitalHR", ["Doctor", "Nurse"])
    a.add_authority("Facilities", ["Floor:2", "Floor:3", "Floor:4", "Floor:5"])
    return a


def test_policy_translation():
    assert openabe_abe.to_openabe_policy(POLICY) == \
        "(Doctor or Nurse) and (Floor in (2-5))"
    assert openabe_abe.to_openabe_attrlist(["Doctor", "Floor:5"]) == "Doctor|Floor=5"


def test_doctor_in_range_can_decrypt(abe):
    enc = abe.encrypt(POLICY, EHR)
    charlie = abe.keygen("GID:Charlie", ["Male", "Doctor", "Floor:4", "Cardiologist"])
    assert abe.decrypt(enc, charlie) == EHR


def test_alice_nurse_can_decrypt(abe):
    enc = abe.encrypt(POLICY, EHR)
    alice = abe.keygen("GID:Alice", ["Female", "Nurse", "Floor:3"])
    assert abe.decrypt(enc, alice) == EHR


def test_boundary_floor_excluded(abe):
    """OpenABE's `in (2-5)` is exclusive: Floor 2 and 5 are NOT in range
    (matches the paper's "Floor > 2 and Floor < 5")."""
    enc = abe.encrypt(POLICY, EHR)
    for f in ("Floor:2", "Floor:5"):
        k = abe.keygen(f"GID:D{f}", ["Doctor", f])
        assert abe.decrypt(enc, k) is None


def test_wrong_floor_cannot_decrypt(abe):
    enc = abe.encrypt(POLICY, EHR)
    bob = abe.keygen("GID:Bob", ["Male", "Doctor", "Floor:6"])
    assert abe.decrypt(enc, bob) is None


def test_wrong_role_cannot_decrypt(abe):
    enc = abe.encrypt(POLICY, EHR)
    eve = abe.keygen("GID:Eve", ["Female", "Cardiologist", "Floor:3"])
    assert abe.decrypt(enc, eve) is None
