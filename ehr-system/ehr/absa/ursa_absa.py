"""
Ursa-backed ABSA -- the paper's *exact* cryptographic stack for signatures.

The paper implemented its ABSA module on **Hyperledger Ursa** (its BLS
signature aggregation over BN254). This module drives the real Ursa library
through a small Rust CLI shim (``.tools/ursa-absa``, built from Ursa 0.3.7 with
the ``bls_bn254`` feature) via subprocess, exposing the same interface as the
pure-Python :mod:`ehr.absa.absa` backend so the rest of the system can use
either interchangeably.

Mapping to Ursa's ``bls`` module:

    setup            -> Generator::new            (public parameter IP)
    extract(gid,att) -> SignKey::new(seed=H(gid|att)) + VerKey::new(gen, sk)
    sign             -> Bls::sign
    aggregate        -> MultiSignature::new
    verify_threshold -> Bls::verify_multi_sig (aggregating verkeys) + |S| >= t

Build the shim once with::

    cd .tools/ursa-absa && cargo build --release

If the binary is absent, :func:`available` returns False and callers fall back
to the pure-Python backend.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence

from ehr.absa.absa import ThresholdResult   # reuse the shared result type

_DEFAULT_BIN = (Path(__file__).resolve().parents[2]
                / ".tools" / "ursa-absa" / "target" / "release" / "ursa_absa")
URSA_BIN = Path(os.environ.get("URSA_ABSA_BIN", str(_DEFAULT_BIN)))


def available() -> bool:
    """True iff the compiled Ursa shim binary is present and runnable."""
    return URSA_BIN.exists() and os.access(URSA_BIN, os.X_OK)


@dataclass
class UrsaSigningKey:
    """A participant's Ursa signing material for one attribute."""

    gid: str
    attribute: str
    sk_hex: str
    vk_hex: str

    @property
    def vk(self) -> str:            # parallels absa.SigningKey.vk
        return self.vk_hex


def _run(*args: str) -> dict:
    out = subprocess.run([str(URSA_BIN), *args],
                         capture_output=True, text=True, timeout=30)
    if out.returncode != 0:
        raise RuntimeError(f"ursa shim failed: {out.stdout.strip()} {out.stderr.strip()}")
    data = json.loads(out.stdout.strip())
    if "error" in data:
        raise RuntimeError(f"ursa shim error: {data['error']}")
    return data


def _seed(gid: str, attribute: str) -> str:
    # Ursa's BN254 SignKey needs a 32-byte seed; bind it to GID+attribute.
    return hashlib.sha256(f"{gid}|{attribute}".encode()).hexdigest()


class UrsaABSA:
    """ABSA backend driven by the real Hyperledger Ursa library."""

    name = "ursa"

    def __init__(self):
        if not available():
            raise FileNotFoundError(
                f"Ursa shim not built at {URSA_BIN}. "
                f"Run: cd .tools/ursa-absa && cargo build --release")
        # Initial Setup(lambda) -> IP : a shared BLS generator.
        self.generator: str = _run("setup")["generator"]

    # --- interface parity with the Python backend -------------------------
    def add_authority(self, name: str, attribute: str) -> None:
        """No-op: Ursa signing keys are derived per (GID, attribute) via the
        deterministic seed, so authorities need no explicit setup here."""

    # --- Authority Setup + Extract (deterministic, GID-bound) -------------
    def extract(self, gid: str, attribute: str) -> UrsaSigningKey:
        kp = _run("keygen", "--gen", self.generator, "--seed", _seed(gid, attribute))
        return UrsaSigningKey(gid=gid, attribute=attribute,
                              sk_hex=kp["sign_key"], vk_hex=kp["ver_key"])

    # --- Sign --------------------------------------------------------------
    def sign(self, message: bytes, key: UrsaSigningKey) -> str:
        return _run("sign", "--sk", key.sk_hex, "--msg", message.hex())["signature"]

    # --- Signature Aggregation --------------------------------------------
    def aggregate(self, signatures: Sequence[str]) -> str:
        return _run("aggregate", "--sigs", ",".join(signatures))["multisig"]

    def verify(self, message: bytes, signature: str, vk_hex: str) -> bool:
        return _run("verify", "--gen", self.generator, "--vk", vk_hex,
                    "--msg", message.hex(), "--sig", signature)["valid"]

    # --- (t, n) threshold verification ------------------------------------
    def verify_threshold(self, message: bytes, signatures: Sequence[str],
                         vks: Sequence[str], t: int) -> ThresholdResult:
        multisig = self.aggregate(signatures)
        res = _run("verify-multi", "--gen", self.generator,
                   "--vks", ",".join(vks), "--msg", message.hex(),
                   "--multisig", multisig)
        sig_ok = bool(res["valid"])
        n = len(signatures)
        return ThresholdResult(
            accepted=sig_ok and n >= t,
            verified_count=n, threshold=t, total=n, signature_valid=sig_ok,
        )
