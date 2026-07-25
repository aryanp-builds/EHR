"""
One-time self-destructing URLs for EHR addresses.

The paper hands a data user a *one-time* URL (via a service like ``1ty.me``)
that resolves to the off-chain EHR address (the IPFS CID) and becomes invalid
after a single access (Guo et al., IEEE TNSM 2023, Section IV-C / VI-C).  This
module provides an in-process equivalent: a token maps to a CID exactly once.
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from typing import Dict, Optional


@dataclass
class OneTimeUrlService:
    """Issues and resolves single-use tokens pointing at IPFS CIDs."""

    _map: Dict[str, str] = field(default_factory=dict)
    _used: set = field(default_factory=set)
    base: str = "https://1ty.me/"

    def issue(self, cid: str) -> str:
        """Create a one-time URL for ``cid`` and return it."""
        token = secrets.token_urlsafe(12)
        self._map[token] = cid
        return self.base + token

    def resolve(self, url: str) -> Optional[str]:
        """Resolve a one-time URL to its CID, then invalidate it.

        Returns ``None`` if the token is unknown or was already consumed.
        """
        token = url.rsplit("/", 1)[-1]
        if token in self._used or token not in self._map:
            return None
        self._used.add(token)
        return self._map.pop(token)
