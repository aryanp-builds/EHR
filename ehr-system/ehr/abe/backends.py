"""
MA-ABE backend selection: pure-Python CP-ABE or the exact paper stack (OpenABE).

Both backends expose the same interface used by the application layer::

    add_authority(name, attributes) -> None
    keygen(gid, attributes)         -> user_key
    encrypt(policy, plaintext)      -> encrypted object
    decrypt(encrypted, user_key)    -> bytes | None

* :class:`ehr.abe.maabe.MultiAuthorityABE` -- pure Python (py_ecc BLS12-381).
* :class:`ehr.abe.openabe_abe.OpenABE_CPABE` -- drives the real OpenABE CLI.

``get_abe("auto")`` prefers OpenABE when its tools are built, else Python.
"""
from __future__ import annotations


def get_abe(backend: str = "auto"):
    """Return an MA-ABE backend instance.

    * ``"python"`` -> :class:`MultiAuthorityABE`
    * ``"openabe"`` -> real OpenABE (raises if not built)
    * ``"auto"``   -> OpenABE if available, else Python
    """
    if backend in ("openabe", "auto"):
        from ehr.abe import openabe_abe
        if openabe_abe.available():
            return openabe_abe.OpenABE_CPABE()
        if backend == "openabe":
            raise FileNotFoundError(
                "OpenABE backend requested but the CLI is not built. "
                "Run scripts/setup_openabe.sh")
    from ehr.abe.maabe import MultiAuthorityABE
    return MultiAuthorityABE()
