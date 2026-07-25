"""
Paillier homomorphic encryption for privacy-preserving analytics on EHR data.

Implements the paper's use of the Paillier cryptosystem (Guo et al., IEEE TNSM
2023, Sections IV-A and V-C): an insurance company can perform additive and
scalar-multiplicative computations on *encrypted* EHR values without ever
decrypting them, and can settle a predictive claim by checking whether a target
value equals the recorded value -- again without seeing the plaintext.

The Paillier scheme is additively homomorphic:

    Dec( Enc(a) * Enc(b) )      = a + b            (ciphertext product -> sum)
    Dec( Enc(a) ^ k )           = a * k            (ciphertext power   -> scale)

We wrap the audited ``phe`` library and add the paper's "security claim" check
of Section V-C, in which the insurer verifies ``M_a == M`` on ciphertexts by
testing whether ``Enc(M_a) * Enc(M)^{-1}`` decrypts to 0.
"""
from __future__ import annotations

from dataclasses import dataclass

from phe import paillier


@dataclass
class HeContext:
    """A Paillier key context (public key for the analysts, private for owner)."""

    public_key: paillier.PaillierPublicKey
    private_key: paillier.PaillierPrivateKey

    @classmethod
    def generate(cls, n_length: int = 2048) -> "HeContext":
        """Key Generation. ``n_length`` is the modulus bit size (paper varies
        128..2048 in Fig. 11)."""
        pub, priv = paillier.generate_paillier_keypair(n_length=n_length)
        return cls(public_key=pub, private_key=priv)

    # --- basic encryption -------------------------------------------------
    def encrypt(self, value: int) -> paillier.EncryptedNumber:
        return self.public_key.encrypt(value)

    def decrypt(self, ct: paillier.EncryptedNumber) -> int:
        return self.private_key.decrypt(ct)


# ---------------------------------------------------------------------------
# Homomorphic operations (computed by a party holding only the public key)
# ---------------------------------------------------------------------------
def homomorphic_add(ct_a: paillier.EncryptedNumber,
                    ct_b: paillier.EncryptedNumber) -> paillier.EncryptedNumber:
    """Enc(a) (+) Enc(b) = Enc(a + b).  Additive homomorphism."""
    return ct_a + ct_b


def homomorphic_scalar_mul(ct: paillier.EncryptedNumber,
                           k: int) -> paillier.EncryptedNumber:
    """Enc(a) (x) k = Enc(a * k).  Scalar (plaintext) multiplication."""
    return ct * k


def homomorphic_weighted_sum(cts, weights) -> paillier.EncryptedNumber:
    """Compute Enc(sum_i w_i * a_i) from ciphertexts and plaintext weights.

    Useful for predictive analytics (e.g. a risk score that is a linear model
    over encrypted biometric readings).
    """
    acc = None
    for ct, w in zip(cts, weights):
        term = ct * w
        acc = term if acc is None else acc + term
    return acc


# ---------------------------------------------------------------------------
# Section V-C: privacy-preserving insurance claim verification
# ---------------------------------------------------------------------------
def claim_is_settled(ctx: HeContext,
                     ct_target: paillier.EncryptedNumber,
                     ct_actual: paillier.EncryptedNumber) -> bool:
    """Return True iff the predictive claim value equals the recorded value.

    Realises the paper's check ``Enc(M_a) * Enc(M)^{-1} == Enc(0)``: the insurer
    subtracts the two ciphertexts homomorphically and asks the data owner to
    confirm whether the result decrypts to 0 -- so the claim can be settled
    (``M_a == M``) without the insurer learning either plaintext.

    In this reference implementation the owner-side decryption is performed via
    ``ctx`` to demonstrate the end-to-end result.
    """
    difference = ct_target - ct_actual         # Enc(M_a) * Enc(M)^{-1}
    return ctx.decrypt(difference) == 0
