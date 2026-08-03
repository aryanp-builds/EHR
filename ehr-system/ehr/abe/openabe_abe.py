"""
OpenABE-backed MA-ABE -- the paper's *exact* cryptographic stack for encryption.

The paper implemented its MA-ABE module on **OpenABE** (the Zeutro OpenABE
toolkit), driving its ``oabe_setup / oabe_keygen / oabe_enc / oabe_dec`` command
line tools (paper Section VI-A). This module drives those exact tools -- built
from source under ``.tools/openabe`` -- via subprocess, exposing the same
interface as the pure-Python :class:`ehr.abe.maabe.MultiAuthorityABE` so the two
are interchangeable.

Reproduces the paper's Phase 1-4 flow:

    oabe_setup  -s CP -p org1
    oabe_keygen -s CP -p org1 -i "Female|Nurse|Floor=3|RespSpecialist" -o alice
    oabe_enc    -s CP -p org1 -e "((Doctor or Nurse) and (Floor in (2-5)))" ...
    oabe_dec    -s CP -p org1 -k alice.key -i ct -o pt

If OpenABE is not built, :func:`available` returns False and callers fall back
to the pure-Python CP-ABE backend.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence

_ROOT = Path(__file__).resolve().parents[2] / ".tools" / "openabe"
_CLI = _ROOT / "cli"
# OpenABE's own libs live in root/lib; RELIC + bundled OpenSSL 1.1 in deps/root/lib.
_LIBS = [_ROOT / "root" / "lib", _ROOT / "deps" / "root" / "lib"]


def available() -> bool:
    """True iff the OpenABE CLI tools are built."""
    return all((_CLI / t).exists()
               for t in ("oabe_setup", "oabe_keygen", "oabe_enc", "oabe_dec"))


def _env() -> dict:
    env = dict(os.environ)
    libs = ":".join(str(p) for p in _LIBS)
    env["LD_LIBRARY_PATH"] = f"{libs}:{env.get('LD_LIBRARY_PATH', '')}"
    return env


# ---------------------------------------------------------------------------
# Attribute / policy translation (project format -> OpenABE format)
# ---------------------------------------------------------------------------
def to_openabe_attribute(attr: str) -> str:
    """``Floor:5`` -> ``Floor=5`` (numeric); plain names pass through."""
    m = re.fullmatch(r"([A-Za-z_]\w*):(\d+)", attr)
    return f"{m.group(1)}={m.group(2)}" if m else attr


def to_openabe_attrlist(attrs: Sequence[str]) -> str:
    return "|".join(to_openabe_attribute(a) for a in attrs)


def to_openabe_policy(policy: str) -> str:
    """Translate the project's policy syntax to OpenABE's.

    ``Floor in 2-5`` -> ``(Floor in (2-5))``; ``and``/``or`` are shared.
    """
    return re.sub(r"([A-Za-z_]\w*)\s+in\s+(\d+)\s*-\s*(\d+)",
                  r"(\1 in (\2-\3))", policy)


# ---------------------------------------------------------------------------
# Data handles
# ---------------------------------------------------------------------------
@dataclass
class OpenABEUserKey:
    gid: str
    attributes: List[str]
    key_bytes: bytes


@dataclass
class OpenABEEncrypted:
    policy: str
    ciphertext: bytes


# ---------------------------------------------------------------------------
# Backend
# ---------------------------------------------------------------------------
class OpenABE_CPABE:
    """MA-ABE backend driven by the real OpenABE CLI (paper's exact stack)."""

    name = "openabe"

    def __init__(self, prefix: str = "org1"):
        if not available():
            raise FileNotFoundError(
                f"OpenABE CLI not built under {_CLI}. Build it via "
                f"scripts/setup_openabe.sh")
        self.prefix = prefix
        self._dir = Path(tempfile.mkdtemp(prefix="openabe_"))
        self._numeric: set[str] = set()
        self._setup()

    def __del__(self):
        shutil.rmtree(getattr(self, "_dir", ""), ignore_errors=True)

    def _run(self, *args: str, cwd: Optional[Path] = None) -> subprocess.CompletedProcess:
        return subprocess.run([str(_CLI / args[0]), *args[1:]],
                              cwd=str(cwd or self._dir), env=_env(),
                              capture_output=True, text=True, timeout=120)

    # --- Phase 1: System Setup --------------------------------------------
    def _setup(self):
        r = self._run("oabe_setup", "-s", "CP", "-p", self.prefix)
        if r.returncode != 0:
            raise RuntimeError(f"oabe_setup failed: {r.stderr or r.stdout}")

    def add_authority(self, name: str, attributes: Sequence[str]) -> None:
        """Record attribute names (OpenABE CP is single-authority ``org1``)."""
        for a in attributes:
            if re.fullmatch(r"[A-Za-z_]\w*:\d+", a):
                self._numeric.add(a.split(":")[0])

    # --- Phase 2: Key Generation ------------------------------------------
    def keygen(self, gid: str, attributes: Sequence[str]) -> OpenABEUserKey:
        # A user with no ABE attributes (e.g. the minimal admin role) gets a
        # valid key that decrypts nothing. OpenABE rejects an empty attribute
        # list ("Invalid function input"), so short-circuit instead of shelling.
        if not list(attributes):
            return OpenABEUserKey(gid=gid, attributes=[], key_bytes=b"")
        keyname = f"user_{abs(hash(gid)) % 10**8}"
        r = self._run("oabe_keygen", "-s", "CP", "-p", self.prefix,
                      "-i", to_openabe_attrlist(attributes), "-o", keyname)
        if r.returncode != 0:
            raise RuntimeError(f"oabe_keygen failed: {r.stderr or r.stdout}")
        key_bytes = (self._dir / f"{keyname}.key").read_bytes()
        return OpenABEUserKey(gid=gid, attributes=list(attributes),
                              key_bytes=key_bytes)

    # --- Phase 3: Encrypt --------------------------------------------------
    def encrypt(self, policy: str, plaintext: bytes) -> OpenABEEncrypted:
        (self._dir / "pt.bin").write_bytes(plaintext)
        r = self._run("oabe_enc", "-s", "CP", "-p", self.prefix,
                      "-e", to_openabe_policy(policy), "-i", "pt.bin",
                      "-o", "ct.cpabe")
        if r.returncode != 0:
            raise RuntimeError(f"oabe_enc failed: {r.stderr or r.stdout}")
        return OpenABEEncrypted(policy=policy,
                                ciphertext=(self._dir / "ct.cpabe").read_bytes())

    # --- Phase 4: Decrypt --------------------------------------------------
    def decrypt(self, enc: OpenABEEncrypted,
                user_key: OpenABEUserKey) -> Optional[bytes]:
        (self._dir / "in.cpabe").write_bytes(enc.ciphertext)
        (self._dir / "dec.key").write_bytes(user_key.key_bytes)
        r = self._run("oabe_dec", "-s", "CP", "-p", self.prefix,
                      "-k", "dec.key", "-i", "in.cpabe", "-o", "out.bin")
        out = self._dir / "out.bin"
        if r.returncode != 0 or not out.exists():
            return None
        data = out.read_bytes()
        out.unlink(missing_ok=True)
        return data
