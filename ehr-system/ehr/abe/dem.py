"""
Data Encapsulation Mechanism (DEM) for the CP-ABE KEM/DEM hybrid.

CP-ABE encrypts a random GT *message key*; the actual EHR bytes are encrypted
with a fast symmetric scheme keyed by that message key.  To avoid a native
crypto dependency (which is awkward on bleeding-edge Python), we build an
authenticated stream cipher from the standard library:

    keystream = SHAKE-256(enc_key || nonce)          (XORed with the plaintext)
    tag       = HMAC-SHA-256(mac_key, nonce || ct)   (integrity + authenticity)

This is a standard encrypt-then-MAC construction and is sufficient for a
reference implementation.  For production one would swap in AES-GCM.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass


@dataclass
class DemBlob:
    nonce: bytes
    ciphertext: bytes
    tag: bytes

    def to_dict(self) -> dict:
        return {
            "nonce": self.nonce.hex(),
            "ciphertext": self.ciphertext.hex(),
            "tag": self.tag.hex(),
        }

    @classmethod
    def from_dict(cls, d: dict) -> "DemBlob":
        return cls(bytes.fromhex(d["nonce"]),
                   bytes.fromhex(d["ciphertext"]),
                   bytes.fromhex(d["tag"]))


def _split_keys(key32: bytes) -> tuple[bytes, bytes]:
    enc_key = hashlib.sha256(b"enc|" + key32).digest()
    mac_key = hashlib.sha256(b"mac|" + key32).digest()
    return enc_key, mac_key


def _keystream(enc_key: bytes, nonce: bytes, n: int) -> bytes:
    return hashlib.shake_256(enc_key + nonce).digest(n)


def dem_encrypt(key32: bytes, plaintext: bytes) -> DemBlob:
    enc_key, mac_key = _split_keys(key32)
    nonce = secrets.token_bytes(16)
    ks = _keystream(enc_key, nonce, len(plaintext))
    ct = bytes(p ^ k for p, k in zip(plaintext, ks))
    tag = hmac.new(mac_key, nonce + ct, hashlib.sha256).digest()
    return DemBlob(nonce=nonce, ciphertext=ct, tag=tag)


def dem_decrypt(key32: bytes, blob: DemBlob) -> bytes:
    enc_key, mac_key = _split_keys(key32)
    expected = hmac.new(mac_key, blob.nonce + blob.ciphertext,
                        hashlib.sha256).digest()
    if not hmac.compare_digest(expected, blob.tag):
        raise ValueError("DEM authentication failed (wrong key or tampering)")
    ks = _keystream(enc_key, blob.nonce, len(blob.ciphertext))
    return bytes(c ^ k for c, k in zip(blob.ciphertext, ks))
