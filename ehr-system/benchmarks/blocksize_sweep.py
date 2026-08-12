#!/usr/bin/env python3
"""
Live block-size sweep for the 4-org Fabric network (FAST — no rebuilds).

For each orderer block size (MaxMessageCount) in 5, 10, 15, 20 this:
  1. changes the block size on the LIVE channel with a config-update
     (fabric-4org/set_blocksize.sh, ~2-3 s, no rebuild, no ledger wipe),
  2. runs a live Hyperledger Caliper load,
  3. measures throughput, latency, and communication overhead (bytes committed
     per transaction, read from the real committed blocks).

Results are written incrementally to results/blocksize.json, which
benchmarks.perf_eval reads to add the Block Size + Communication Overhead tests
to the report. The network is left running at the default block size (10).

    python -m benchmarks.blocksize_sweep            # 5, 10, 15, 20
    python -m benchmarks.blocksize_sweep 5 10       # a subset

Requires the 4-org network to be UP. Runs in ~4-6 min (dominated by the Caliper
load runs, not rebuilds).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NET = ROOT / "fabric-4org"
CFG = NET / "configtx.yaml"
RESULTS = ROOT / "results"
OUT = RESULTS / "blocksize.json"

BLOCK_SIZES = [int(x) for x in sys.argv[1:]] or [5, 10, 15, 20]
DEFAULT_BS = 10


def sh(cmd, timeout=500):
    return subprocess.run(["bash", "-lc", cmd], capture_output=True, text=True, timeout=timeout)


def peer(cmd, timeout=60):
    """Run a peer CLI command with the org1 Fabric env sourced."""
    return sh(f'source "{ROOT}/scripts/fabric_env_4org.sh" org1 >/dev/null 2>&1 && {cmd}', timeout)


def set_blocksize(bs):
    """Change the block size on the LIVE channel via a config-update (no rebuild)."""
    r = sh(f'bash "{NET}/set_blocksize.sh" {bs}', timeout=90)
    print(f"  set block size {bs}: {r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-120:]}")
    time.sleep(3)  # let the new config block propagate


def height():
    for _ in range(4):
        out = peer("peer channel getinfo -c mychannel").stdout
        m = re.search(r'"height"\s*:\s*(\d+)', out)
        if m:
            return int(m.group(1))
        time.sleep(1)
    return None


def warmup(tries=10):
    """Commit real writes until one succeeds, confirming the network accepts
    transactions again after a block-size change. Returns True when ready."""
    import uuid
    inv = ('peer chaincode invoke -o localhost:7050 --ordererTLSHostnameOverride '
           'orderer.example.com --tls --cafile "$ORDERER_CA" -C mychannel -n ehr '
           '--waitForEvent --peerAddresses localhost:7051 '
           '--tlsRootCertFiles "$CORE_PEER_TLS_ROOTCERT_FILE" '
           "-c '{\"function\":\"RegisterEHR\",\"Args\":[\"warm:%s\",\"g\",\"c\",\"(Doctor)\"]}'")
    for _ in range(tries):
        r = peer(inv % uuid.uuid4().hex[:8], timeout=30)
        if "status:200" in (r.stdout + r.stderr) or "VALID" in (r.stdout + r.stderr):
            return True
        time.sleep(2)
    return False


def block_bytes(i):
    tmp = f"/tmp/blk_{i}.block"
    r = peer(f'peer channel fetch {i} {tmp} -c mychannel >/dev/null 2>&1; stat -c %s {tmp} 2>/dev/null; rm -f {tmp}')
    try:
        return int(r.stdout.strip().splitlines()[-1])
    except Exception:
        return 0


def caliper_load(label, workers=15, rate=300, txn=90):
    from benchmarks.perf_eval import _caliper_run
    return _caliper_run(label, workers=workers, rate=rate, txnumber=txn, secs=180)


def main():
    RESULTS.mkdir(exist_ok=True)
    if "ehr_ccaas_4org" not in sh("docker ps --format '{{.Names}}'").stdout:
        print("4-org network is not up — start it first (bash start-dev.sh --full).")
        return
    rows = []
    for bs in BLOCK_SIZES:
        print(f"\n=== block size {bs}: live config-update ===", flush=True)
        set_blocksize(bs)
        if not warmup():
            print(f"  block size {bs}: network not accepting tx, skipping")
            rows.append({"bs": bs, "tps": None})
            OUT.write_text(json.dumps({"rows": rows, "generated": time.time()}, indent=2))
            continue
        h0 = height()
        print(f"  running caliper load (height {h0}) ...", flush=True)
        res = caliper_load(f"bs{bs}")
        if not res or res.get("succ", 0) == 0:          # cold round -> warm up and retry once
            warmup()
            res = caliper_load(f"bs{bs}b")
        h1 = height()
        # communication overhead: bytes committed per transaction over the load
        bpt, total = 0, 0
        n = (res or {}).get("succ", 0)
        if h0 and h1 and h1 > h0 and n:
            total = sum(block_bytes(i) for i in range(h0, h1))
            bpt = total / n if n else 0
        row = {"bs": bs,
               "tps": (res or {}).get("tps"),
               "latency": (res or {}).get("avg"),
               "blocks": (h1 - h0) if (h0 and h1) else None,
               "committed": n,
               "total_bytes": total,
               "bytes_per_tx": round(bpt)}
        rows.append(row)
        print(f"  bs={bs}: tps={row['tps']} lat={row['latency']} bytes/tx={row['bytes_per_tx']}")
        OUT.write_text(json.dumps({"rows": rows, "generated": time.time()}, indent=2))

    # restore default block size (live) and leave the network running
    print(f"\n=== restoring default block size {DEFAULT_BS} ===", flush=True)
    set_blocksize(DEFAULT_BS)
    print(f"done. results -> {OUT}")


if __name__ == "__main__":
    main()
