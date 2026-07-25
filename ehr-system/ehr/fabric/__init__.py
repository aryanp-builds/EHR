"""Blockchain layer: shared model, local ledger, and Fabric driver."""
from __future__ import annotations


def get_ledger(backend: str = "local"):
    """Return a ledger backend.

    * ``"local"``  -> in-process hash-chained :class:`LocalLedger` (default).
    * ``"fabric"`` -> :class:`FabricLedger` driving Hyperledger Fabric via the
      ``peer`` CLI (requires ``scripts/setup_fabric.sh`` to have run and the org
      environment to be sourced).
    """
    if backend == "local":
        from ehr.fabric.ledger import LocalLedger
        return LocalLedger()
    if backend == "fabric":
        from ehr.fabric.fabric_driver import FabricLedger
        return FabricLedger()
    raise ValueError(f"unknown ledger backend: {backend!r}")
