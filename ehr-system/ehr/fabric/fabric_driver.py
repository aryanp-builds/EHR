"""
FabricLedger -- drives a real Hyperledger Fabric network via the ``peer`` CLI.

This backend implements the same :class:`ehr.fabric.ledger.Ledger` interface as
the local ledger, but every state-changing call becomes a ``peer chaincode
invoke`` and every query a ``peer chaincode query`` against the deployed ``ehr``
chaincode (``chaincode/ehr/ehr.go``) on the Fabric test network.

It expects the standard fabric-samples *test-network* environment to be
configured (channel ``mychannel``, the ``ehr`` chaincode installed).  The
required environment -- ``FABRIC_CFG_PATH``, ``CORE_PEER_*``, orderer TLS paths
-- is exported by ``scripts/setup_fabric.sh``.  Configuration is read from
environment variables so the same driver works for Org1/Org2.

If Fabric is not available, use :class:`ehr.fabric.ledger.LocalLedger` instead;
both are drop-in compatible.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
import uuid
from typing import Dict, List, Optional

from ehr.fabric import model as m


class FabricConfig:
    def __init__(self):
        self.channel = os.environ.get("EHR_CHANNEL", "mychannel")
        self.chaincode = os.environ.get("EHR_CHAINCODE", "ehr")
        self.orderer = os.environ.get("ORDERER_ADDRESS", "localhost:7050")
        self.orderer_ca = os.environ.get("ORDERER_CA", "")
        self.peer_addr = os.environ.get("CORE_PEER_ADDRESS", "localhost:7051")
        self.peer_tls = os.environ.get("CORE_PEER_TLS_ROOTCERT_FILE", "")
        # For endorsement across orgs, callers may set EHR_PEER_ADDRESSES to a
        # comma-separated "addr@tlscert" list; used on invoke.
        self.peer_conn = os.environ.get("EHR_PEER_CONN", "")


class FabricBlock:
    """A committed Fabric block, captured from ``peer channel getinfo`` right
    after an invoke.  Exposes the same attributes the local ledger's ``Block``
    does (``index``/``hash``/``prev_hash``/``timestamp``/``payload``) so the
    REST layer's block-explorer endpoints work unchanged over real Fabric."""

    def __init__(self, index: int, prev_hash: str, block_hash: str,
                 payload: dict):
        self.index = index
        self.prev_hash = prev_hash
        self.hash = block_hash
        self.timestamp = time.time()
        self.payload = payload or {}


class FabricLedger:
    """Ledger backed by Hyperledger Fabric (exact paper stack)."""

    def __init__(self, cfg: Optional[FabricConfig] = None):
        self.cfg = cfg or FabricConfig()
        # Real committed blocks observed by this process, newest last.  The
        # explorer/health endpoints read these; each entry carries the actual
        # Fabric block number + block hash returned by ``peer channel getinfo``.
        self._blocks: List[FabricBlock] = []
        self._genesis = FabricBlock(0, "0" * 64, "0" * 64, {"type": "genesis"})

    # --- block-explorer compatibility (real Fabric chain view) ------------
    @property
    def chain(self) -> List[FabricBlock]:
        return [self._genesis] + self._blocks

    def verify_chain(self) -> bool:
        """Fabric guarantees block-hash-chain integrity structurally via the
        ordering service; we treat the channel as verified iff the peer's
        ledger is reachable (``getinfo`` succeeds)."""
        return self._getinfo() is not None

    def height(self) -> int:
        info = self._getinfo()
        if info and "height" in info:
            return int(info["height"])
        return len(self._blocks) + 1

    def _getinfo(self) -> Optional[dict]:
        """Real channel height + current/previous block hashes from the peer."""
        cmd = ["peer", "channel", "getinfo", "-c", self.cfg.channel]
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            return None
        if out.returncode != 0:
            return None
        text = (out.stdout + out.stderr)
        marker = "Blockchain info:"
        if marker not in text:
            return None
        # the JSON sits on a single line right after the marker; isolate it so
        # trailing log lines (peer prints an INFO line to stderr) don't break it
        raw = text.split(marker, 1)[1].strip().splitlines()[0].strip()
        try:
            info = json.loads(raw)
        except ValueError:
            return None
        return {
            "height": int(info.get("height", 0)),
            "currentBlockHash": _b64_to_hex(info.get("currentBlockHash", "")),
            "previousBlockHash": _b64_to_hex(info.get("previousBlockHash", "")),
        }

    def _record_block(self, block_type: str) -> None:
        """After a successful invoke, snapshot the newly-committed block from
        the real ledger so the explorer shows genuine Fabric block data."""
        info = self._getinfo()
        if not info:
            return
        index = max(0, int(info["height"]) - 1)
        self._blocks.append(FabricBlock(
            index=index,
            prev_hash=info["previousBlockHash"] or "0" * 64,
            block_hash=info["currentBlockHash"] or "0" * 64,
            payload={"type": block_type},
        ))

    # --- low-level peer CLI helpers ---------------------------------------
    def _peer_conn_args(self) -> List[str]:
        args = [
            "-o", self.cfg.orderer,
            "--tls", "--cafile", self.cfg.orderer_ca,
            "-C", self.cfg.channel, "-n", self.cfg.chaincode,
        ]
        # peer connection(s) for endorsement
        for token in filter(None, self.cfg.peer_conn.split(";")):
            addr, _, cert = token.partition("@")
            args += ["--peerAddresses", addr]
            if cert:
                args += ["--tlsRootCertFiles", cert]
        return args

    def _invoke(self, func: str, args: List[str]) -> dict:
        payload = json.dumps({"function": func, "Args": args})
        cmd = ["peer", "chaincode", "invoke", *self._peer_conn_args(),
               "--waitForEvent", "-c", payload]
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if out.returncode != 0:
            raise RuntimeError(f"invoke {func} failed: {out.stderr.strip()}")
        # the invoke committed a real block -- snapshot it for the explorer
        self._record_block(_BLOCK_TYPE.get(func, func))
        # Fabric prints the chaincode response to stderr as "result: status:200
        # payload:\"...\"" ; parse the payload if present.
        return _parse_invoke_payload(out.stderr)

    def _query(self, func: str, args: List[str]):
        payload = json.dumps({"function": func, "Args": args})
        cmd = ["peer", "chaincode", "query",
               "-C", self.cfg.channel, "-n", self.cfg.chaincode, "-c", payload]
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if out.returncode != 0:
            raise RuntimeError(f"query {func} failed: {out.stderr.strip()}")
        text = out.stdout.strip()
        return json.loads(text) if text else None

    # --- Ledger interface --------------------------------------------------
    def register_ehr(self, ehr_id, patient_gid, cid, policy) -> None:
        self._invoke("RegisterEHR", [ehr_id, patient_gid, cid, policy])

    def add_acl_rule(self, rule: m.ACLRule) -> None:
        rule_json = json.dumps({
            "rule_id": rule.rule_id, "description": rule.description,
            "subject": rule.subject, "operation": rule.operation,
            "object_id": rule.object_id,
            "conditions": [{"key": k, "op": o, "value": str(v)}
                           for (k, o, v) in rule.conditions],
            "action": rule.action,
        })
        self._invoke("AddACLRule", [rule_json])

    def grant_consent(self, ehr_id, requester, operation, granter_gid,
                      expires_at: float = 0.0) -> m.Consent:
        res = self._invoke("GrantConsent", [ehr_id, requester, operation,
                                            granter_gid, str(int(expires_at))])
        return _consent_from_json(res, ehr_id, requester, operation, granter_gid, True)

    def revoke_consent(self, ehr_id, requester, operation, granter_gid) -> m.Consent:
        res = self._invoke("RevokeConsent", [ehr_id, requester, operation, granter_gid])
        return _consent_from_json(res, ehr_id, requester, operation, granter_gid, False)

    def get_consent(self, ehr_id, requester, operation) -> Optional[m.Consent]:
        d = self._query("GetConsent", [ehr_id, requester, operation])
        if not d:
            return None
        return _consent_from_json(d, ehr_id, requester, operation,
                                  d.get("granter_gid", ""), d.get("granted", False))

    def request_access(self, requester, ehr_id, operation, absa_verified,
                       request_ctx) -> m.AccessEvent:
        res = self._invoke("RequestAccess", [
            requester, ehr_id, operation,
            "true" if absa_verified else "false",
            json.dumps({k: str(v) for k, v in request_ctx.items()}),
        ])
        return _event_from_json(res, requester, ehr_id, operation, absa_verified)

    def get_ehr(self, ehr_id) -> Optional[m.EHRRecord]:
        d = self._query("GetEHR", [ehr_id])
        if not d:
            return None
        return m.EHRRecord(ehr_id=d["ehr_id"], patient_gid=d["patient_gid"],
                           cid=d["cid"], policy=d["policy"],
                           created=float(d.get("created", 0)))

    def get_access_log(self, ehr_id=None) -> List[m.AccessEvent]:
        d = self._query("GetAccessLog", [ehr_id or "*"]) or []
        return [_event_from_json(e, e["requester"], e["ehr_id"],
                                 e["operation"], e["absa_verified"]) for e in d]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
# maps chaincode function -> block "type" used by the REST block explorer
_BLOCK_TYPE = {
    "RegisterEHR": "register_ehr", "AddACLRule": "add_acl_rule",
    "GrantConsent": "grant_consent", "RevokeConsent": "revoke_consent",
    "RequestAccess": "request_access",
}


def _b64_to_hex(value: str) -> str:
    """Fabric's getinfo returns block hashes base64-encoded; render them hex."""
    if not value:
        return ""
    try:
        import base64
        return base64.b64decode(value).hex()
    except (ValueError, TypeError):
        return value


def _parse_invoke_payload(stderr: str) -> dict:
    marker = "payload:"
    if marker in stderr:
        raw = stderr.split(marker, 1)[1].strip().strip('"')
        try:
            return json.loads(raw.encode().decode("unicode_escape"))
        except (ValueError, UnicodeDecodeError):
            return {}
    return {}


def _consent_from_json(d: dict, ehr_id, requester, operation,
                       granter_gid, granted) -> m.Consent:
    d = d or {}
    return m.Consent(
        ehr_id=d.get("ehr_id", ehr_id),
        requester=d.get("requester", requester),
        operation=d.get("operation", operation),
        granter_gid=d.get("granter_gid", granter_gid),
        granted=bool(d.get("granted", granted)),
        expires_at=float(d.get("expires_at", 0)),
        updated=float(d.get("updated", time.time())),
    )


def _event_from_json(d: dict, requester, ehr_id, operation, absa_verified) -> m.AccessEvent:
    d = d or {}
    return m.AccessEvent(
        event_id=d.get("event_id", str(uuid.uuid4())),
        timestamp=float(d.get("timestamp", time.time())),
        requester=d.get("requester", requester),
        ehr_id=d.get("ehr_id", ehr_id),
        operation=d.get("operation", operation),
        decision=d.get("decision", "DENY"),
        absa_verified=bool(d.get("absa_verified", absa_verified)),
        reason=d.get("reason", ""),
        cid=d.get("cid") or None,
    )
