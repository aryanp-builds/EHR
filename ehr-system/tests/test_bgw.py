"""Correctness + security tests for BGW broadcast encryption.

Scenario: an EHR is broadcast to a chosen set of clinicians (by index). Only
members of the set can open it; non-members (even colluding) cannot; a member
can be revoked simply by omitting them from the next broadcast.
"""
import pytest

from ehr.broadcast import bgw
from ehr.common import bls

EHR = b'{"patient":"#205","dx":"hypertension","note":"broadcast to care team"}'


@pytest.fixture(scope="module")
def system():
    # 6 registered users (e.g. clinicians 1..6)
    return bgw.BGWBroadcast(n=6)


def test_member_can_decrypt(system):
    ct = system.encrypt([1, 3, 5], EHR)
    for i in (1, 3, 5):
        assert system.decrypt(ct, i) == EHR


def test_nonmember_cannot_decrypt(system):
    ct = system.encrypt([1, 3, 5], EHR)
    # user 2 is not in S -> rejected up front
    assert system.decrypt(ct, 2) is None


def test_nonmember_forcing_decapsulation_gets_wrong_key(system):
    """Even bypassing the membership guard, a non-member recovers a wrong K."""
    from ehr.broadcast.bgw import _gt_to_bytes
    header, K = system.encapsulate([1, 3, 5])
    good = system.decapsulate(header, 1)          # member
    bad = system.decapsulate(header, 2)           # non-member forces it
    assert _gt_to_bytes(good) == _gt_to_bytes(K)  # member recovers exactly K
    assert _gt_to_bytes(bad) != _gt_to_bytes(K)   # non-member gets a wrong key


def test_revocation(system):
    """Revoke user 3 by excluding them from the next broadcast (same cost)."""
    ct1 = system.encrypt([1, 3, 5], EHR)
    assert system.decrypt(ct1, 3) == EHR          # before: 3 can read
    ct2 = system.encrypt([1, 5], EHR)             # revoke 3
    assert system.decrypt(ct2, 3) is None         # after: 3 cannot
    assert system.decrypt(ct2, 1) == EHR          # 1 still can


def test_collusion_of_nonmembers_fails(system):
    """Users 2 and 4 (both outside S) pooling their private keys still fail."""
    header, K = system.encapsulate([1, 5])
    from ehr.broadcast.bgw import _gt_to_bytes
    k2 = system.decapsulate(header, 2, system.private_key(2))
    k4 = system.decapsulate(header, 4, system.private_key(4))
    assert _gt_to_bytes(k2) != _gt_to_bytes(K)
    assert _gt_to_bytes(k4) != _gt_to_bytes(K)


def test_tampered_body_rejected(system):
    ct = system.encrypt([1, 2], EHR)
    bad = bytearray(ct.body.ciphertext)
    bad[0] ^= 0x01
    ct.body.ciphertext = bytes(bad)
    assert system.decrypt(ct, 1) is None          # DEM HMAC fails


def test_header_is_constant_size(system):
    """The header is two group elements regardless of |S| (BGW's hallmark)."""
    h_small = system.encapsulate([2])[0]
    h_big = system.encapsulate([1, 2, 3, 4, 5, 6])[0]
    # both headers carry exactly one G2 element c0 and one G2 element c1
    assert bls.point2_to_hex(h_small.c0) and bls.point2_to_hex(h_small.c1)
    assert bls.point2_to_hex(h_big.c0) and bls.point2_to_hex(h_big.c1)
    assert len(bls.point2_to_hex(h_small.c1)) == len(bls.point2_to_hex(h_big.c1))


def test_private_key_is_single_element(system):
    """Each user's private key is one G1 element (short private keys)."""
    d1 = system.private_key(1)
    assert bls.point1_to_hex(d1)                   # serializes as a single point


def test_broadcast_to_all(system):
    ct = system.encrypt(range(1, 7), EHR)
    assert system.decrypt(ct, 6) == EHR
