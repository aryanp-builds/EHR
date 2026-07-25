"""
ABSA backend selection: pure-Python (py_ecc) or the exact paper stack (Ursa).

Both backends expose the same small interface used by the application layer::

    add_authority(name, attribute) -> None
    extract(gid, attribute)        -> key   (key.vk is the verification key)
    sign(message, key)             -> signature
    verify_threshold(message, sigs, vks, t) -> ThresholdResult

* :class:`PythonABSA` wraps :mod:`ehr.absa.absa` (BLS12-381 on py_ecc).
* ``UrsaABSA`` (in :mod:`ehr.absa.ursa_absa`) drives the real Hyperledger Ursa
  library (BN254) via a Rust shim -- the paper's exact stack.

``get_absa("auto")`` prefers Ursa when its shim is built, else falls back to
Python.
"""
from __future__ import annotations

from typing import Sequence

from ehr.absa import absa


class PythonABSA:
    """Pure-Python ABSA backend (py_ecc BLS12-381)."""

    name = "python"

    def __init__(self):
        self.params = absa.initial_setup()
        self.authorities: dict[str, absa.AttributeAuthority] = {}

    def add_authority(self, name: str, attribute: str) -> None:
        self.authorities[attribute] = absa.AttributeAuthority.setup(name, attribute)

    def extract(self, gid: str, attribute: str) -> absa.SigningKey:
        auth = self.authorities[attribute]
        sk = auth.extract(gid)
        return absa.SigningKey(gid=gid, attribute=attribute,
                               authority_name=auth.name, sk=sk,
                               vk=auth.participant_vk(gid))

    def sign(self, message: bytes, key: absa.SigningKey):
        return absa.sign(message, key)

    def verify_threshold(self, message: bytes, sigs: Sequence, vks: Sequence,
                         t: int) -> absa.ThresholdResult:
        return absa.verify_threshold(message, sigs, vks, t)


def get_absa(backend: str = "auto"):
    """Return an ABSA backend instance.

    * ``"python"`` -> :class:`PythonABSA`
    * ``"ursa"``   -> real Hyperledger Ursa (raises if the shim isn't built)
    * ``"auto"``   -> Ursa if available, else Python
    """
    if backend in ("ursa", "auto"):
        from ehr.absa import ursa_absa
        if ursa_absa.available():
            return ursa_absa.UrsaABSA()
        if backend == "ursa":
            raise FileNotFoundError(
                "Ursa backend requested but the shim is not built. "
                "Run: cd .tools/ursa-absa && cargo build --release")
    return PythonABSA()
