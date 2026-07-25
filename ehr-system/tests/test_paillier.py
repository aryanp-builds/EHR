"""Correctness tests for the Paillier homomorphic-encryption module.

Uses a small modulus (n_length=512) to keep the tests fast; real deployments
use 2048 bits (see benchmarks/).
"""
import pytest

from ehr.paillier import he


@pytest.fixture(scope="module")
def ctx():
    return he.HeContext.generate(n_length=512)


def test_encrypt_decrypt_roundtrip(ctx):
    for v in (0, 1, 42, 130, 9999):
        assert ctx.decrypt(ctx.encrypt(v)) == v


def test_additive_homomorphism(ctx):
    a, b = 120, 85            # e.g. two encrypted blood-pressure readings
    ct = he.homomorphic_add(ctx.encrypt(a), ctx.encrypt(b))
    assert ctx.decrypt(ct) == a + b


def test_scalar_multiplication(ctx):
    a, k = 70, 3
    ct = he.homomorphic_scalar_mul(ctx.encrypt(a), k)
    assert ctx.decrypt(ct) == a * k


def test_weighted_sum_predictive_model(ctx):
    """A linear risk model over encrypted readings: sum_i w_i * x_i."""
    readings = [120, 80, 98, 37]          # systolic, diastolic, glucose, temp
    weights = [2, 1, 3, 5]
    cts = [ctx.encrypt(x) for x in readings]
    ct = he.homomorphic_weighted_sum(cts, weights)
    assert ctx.decrypt(ct) == sum(w * x for w, x in zip(weights, readings))


def test_claim_settled_when_equal(ctx):
    """Section V-C: M_a == M -> difference decrypts to 0 -> claim settled."""
    m = 4500
    assert he.claim_is_settled(ctx, ctx.encrypt(m), ctx.encrypt(m)) is True


def test_claim_not_settled_when_different(ctx):
    assert he.claim_is_settled(ctx, ctx.encrypt(4500), ctx.encrypt(4499)) is False
