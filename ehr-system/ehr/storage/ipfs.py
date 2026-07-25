"""
Off-chain EHR storage on IPFS (the paper's edge-node + IPFS layer).

In the architecture (Guo et al., IEEE TNSM 2023, Section IV-C) the MA-ABE
*encrypted* EHR is stored off-chain on an edge node backed by IPFS, and only a
content address (CID) plus a one-time self-destructing URL are handed to the
data user.  The blockchain stores just the address and the access log, never
the EHR itself.

This module provides a small client over the kubo (go-ipfs) HTTP RPC API
(``/api/v0/add`` and ``/api/v0/cat``).  If no IPFS daemon is reachable it falls
back to a **local content-addressed store** that mimics IPFS semantics
(SHA-256-based CIDv1-like identifiers), so the rest of the system -- and the
tests -- work with or without a running daemon.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import requests


DEFAULT_API = os.environ.get("IPFS_API", "http://127.0.0.1:5001")


def _fake_cid(data: bytes) -> str:
    """Deterministic IPFS-like CID for the local fallback store."""
    digest = hashlib.sha256(data).digest()
    return "bafyl" + base64.b32encode(digest).decode().lower().rstrip("=")


@dataclass
class IpfsStore:
    """Client for adding/retrieving encrypted EHR blobs on IPFS.

    Parameters
    ----------
    api_url:
        kubo RPC endpoint (default ``http://127.0.0.1:5001``).
    fallback_dir:
        directory used by the local content-addressed store when no daemon is
        reachable.
    """

    api_url: str = DEFAULT_API
    fallback_dir: Path = Path(".ipfs_local")
    timeout: float = 10.0
    _online: Optional[bool] = None

    # --- connectivity ------------------------------------------------------
    def online(self) -> bool:
        """Return True iff a kubo daemon answers on the RPC API."""
        if self._online is None:
            try:
                r = requests.post(f"{self.api_url}/api/v0/id", timeout=2)
                self._online = r.status_code == 200
            except requests.RequestException:
                self._online = False
        return self._online

    # --- add ---------------------------------------------------------------
    def add_bytes(self, data: bytes) -> str:
        """Store ``data`` and return its CID."""
        if self.online():
            r = requests.post(
                f"{self.api_url}/api/v0/add",
                files={"file": ("ehr.enc", data)},
                params={"cid-version": 1, "pin": "true"},
                timeout=self.timeout,
            )
            r.raise_for_status()
            return r.json()["Hash"]
        return self._local_add(data)

    def add_json(self, obj) -> str:
        return self.add_bytes(json.dumps(obj, separators=(",", ":")).encode())

    # --- cat ---------------------------------------------------------------
    def cat(self, cid: str) -> bytes:
        """Retrieve the bytes stored under ``cid``."""
        if self.online():
            r = requests.post(
                f"{self.api_url}/api/v0/cat",
                params={"arg": cid},
                timeout=self.timeout,
            )
            r.raise_for_status()
            return r.content
        return self._local_cat(cid)

    def cat_json(self, cid: str):
        return json.loads(self.cat(cid).decode())

    # --- local fallback store ---------------------------------------------
    def _local_add(self, data: bytes) -> str:
        self.fallback_dir.mkdir(parents=True, exist_ok=True)
        cid = _fake_cid(data)
        (self.fallback_dir / cid).write_bytes(data)
        return cid

    def _local_cat(self, cid: str) -> bytes:
        path = self.fallback_dir / cid
        if not path.exists():
            raise FileNotFoundError(f"CID {cid} not found in local store")
        return path.read_bytes()
