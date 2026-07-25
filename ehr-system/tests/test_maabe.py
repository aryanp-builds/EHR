"""End-to-end tests for the Multi-Authority CP-ABE module.

Reproduces the paper's Section VI-A example:

* Alice has attributes {Female, Nurse, Floor:3, RespiratorySpecialist}.
* Charlie has attributes {Male, Doctor, Floor:4, Cardiologist}.
* A patient's staff file is encrypted under ``(Doctor or Nurse) and Floor in 2-5``.

Charlie and Alice can both open it; someone lacking the role or on the wrong
floor cannot.  Attributes are spread across several authorities.
"""
import pytest

from ehr.abe.maabe import MultiAuthorityABE


@pytest.fixture(scope="module")
def system():
    ma = MultiAuthorityABE()
    # Three authorities managing disjoint attribute universes.
    ma.add_authority("HospitalHR", ["Doctor", "Nurse", "RespiratorySpecialist",
                                    "Cardiologist"])
    ma.add_authority("FacilitiesDept", [f"Floor:{i}" for i in range(1, 8)])
    ma.add_authority("DemographicsAuth", ["Male", "Female"])
    return ma


@pytest.fixture
def ehr_bytes():
    return b'{"patient":"#205","dx":"hypertension","bp":"150/95","note":"secret"}'


POLICY = "(Doctor or Nurse) and Floor in 2-5"


def test_charlie_doctor_can_decrypt(system, ehr_bytes):
    enc = system.encrypt(POLICY, ehr_bytes)
    charlie = system.keygen("GID:Charlie",
                            ["Male", "Doctor", "Floor:4", "Cardiologist"])
    assert system.decrypt(enc, charlie) == ehr_bytes


def test_alice_nurse_can_decrypt(system, ehr_bytes):
    enc = system.encrypt(POLICY, ehr_bytes)
    alice = system.keygen("GID:Alice",
                          ["Female", "Nurse", "Floor:3", "RespiratorySpecialist"])
    assert system.decrypt(enc, alice) == ehr_bytes


def test_wrong_floor_cannot_decrypt(system, ehr_bytes):
    enc = system.encrypt(POLICY, ehr_bytes)
    bob = system.keygen("GID:Bob", ["Male", "Doctor", "Floor:6"])
    assert system.decrypt(enc, bob) is None


def test_wrong_role_cannot_decrypt(system, ehr_bytes):
    enc = system.encrypt(POLICY, ehr_bytes)
    eve = system.keygen("GID:Eve", ["Female", "Cardiologist", "Floor:3"])
    assert system.decrypt(enc, eve) is None


def test_collusion_is_prevented(system, ehr_bytes):
    """Two unauthorized users must not combine keys to decrypt.

    Bob is a Doctor on the wrong floor; Frank is a Nurse... no wait, Frank only
    has the right Floor but no role.  Individually neither satisfies the policy.
    Because each user's key is randomized by its own ``t``, mixing their key
    components must not help -- we emulate an attacker that swaps in Frank's
    floor key under Bob's core key.
    """
    enc = system.encrypt(POLICY, ehr_bytes)
    bob = system.keygen("GID:Bob", ["Doctor", "Floor:6"])      # role ok, floor bad
    frank = system.keygen("GID:Frank", ["Floor:3"])            # floor ok, role bad
    # Forge a key: Bob's core (K,L) + Bob's Doctor + Frank's Floor:3.
    from ehr.abe import cpabe
    forged = cpabe.UserKey(
        gid="GID:Attacker",
        attributes=["Doctor", "Floor:3"],
        K=bob.K, L=bob.L,
        Kx={"Doctor": bob.Kx["Doctor"], "Floor:3": frank.Kx["Floor:3"]},
    )
    # The floor key was made under Frank's t, not Bob's -> decryption fails.
    assert system.decrypt(enc, forged) is None


def test_tampered_ciphertext_fails_dem(system, ehr_bytes):
    enc = system.encrypt(POLICY, ehr_bytes)
    # Flip a byte in the DEM ciphertext -> HMAC check must fail.
    bad = bytearray(enc.dem.ciphertext)
    bad[0] ^= 0x01
    enc.dem.ciphertext = bytes(bad)
    charlie = system.keygen("GID:Charlie", ["Doctor", "Floor:4"])
    assert system.decrypt(enc, charlie) is None


# --- GID binding (identity) -------------------------------------------------
def _key_fingerprint(uk):
    from ehr.common import bls
    return (bls.point2_to_hex(uk.K), bls.point2_to_hex(uk.L),
            tuple(sorted((a, bls.point2_to_hex(k)) for a, k in uk.Kx.items())))


def test_gid_is_a_stable_identity(system):
    """Re-issuing a key for the SAME GID yields the SAME key (H(gid||alpha))."""
    k1 = system.keygen("GID:Annie", ["Doctor", "Floor:4"])
    k2 = system.keygen("GID:Annie", ["Doctor", "Floor:4"])
    assert _key_fingerprint(k1) == _key_fingerprint(k2)


def test_different_gids_get_unrelated_keys(system):
    k_annie = system.keygen("GID:Annie", ["Doctor", "Floor:4"])
    k_bob = system.keygen("GID:Bob", ["Doctor", "Floor:4"])
    assert k_annie.L != k_bob.L          # different per-user secret t
    assert k_annie.K != k_bob.K


def test_gid_binding_preserves_decryption(system, ehr_bytes):
    """The GID-derived t must not break correctness."""
    enc = system.encrypt(POLICY, ehr_bytes)
    k = system.keygen("GID:Annie", ["Nurse", "Floor:3"])
    assert system.decrypt(enc, k) == ehr_bytes


def test_collusion_across_gids_fails(system, ehr_bytes):
    """Two users, each missing a required attribute, cannot pool their keys.

    Policy needs (Doctor|Nurse) AND Floor in 2-5. User X has the role but wrong
    floor; user Y has the right floor but no role. Mixing X's role-key with Y's
    floor-key must NOT decrypt, because their t values (bound to distinct GIDs)
    differ.
    """
    import copy
    enc = system.encrypt(POLICY, ehr_bytes)
    x = system.keygen("GID:X", ["Doctor", "Floor:6"])       # wrong floor
    y = system.keygen("GID:Y", ["Nurse", "Floor:3"])        # has floor+role...
    # Forge a colluding key: X's identity (K, L) + Y's Floor:3 attribute key.
    forged = copy.deepcopy(x)
    forged.attributes = ["Doctor", "Floor:3"]
    forged.Kx["Floor:3"] = y.Kx["Floor:3"]                  # borrowed from Y
    assert system.decrypt(enc, forged) != ehr_bytes
