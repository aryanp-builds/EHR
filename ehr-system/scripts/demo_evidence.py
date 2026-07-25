#!/usr/bin/env python3
"""
Live "System Evidence" board for the demo video (rendered by demo-evidence.sh).

Put this terminal beside the browser while recording: as records are uploaded and
consent is granted/revoked in the web app, this board updates to PROVE, on camera,
that data is encrypted (ciphertext bytes), where it is stored (IPFS CID), and that
the pointer + access decisions live on the Hyperledger Fabric ledger.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request

API = os.environ.get("API", "http://127.0.0.1:8000")
CHANNEL = os.environ.get("EHR_CHANNEL", "mychannel")
CC = os.environ.get("EHR_CHAINCODE", "ehr")
ONCE = "--once" in sys.argv

RST = "\033[0m"; HDR = "\033[1;36m"; KEY = "\033[1;33m"; OK = "\033[1;32m"
ENC = "\033[1;35m"; DEN = "\033[1;31m"; DIM = "\033[2m"
BAR = "═" * 68


def _get_json(url, timeout=4):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None


def _peer_height():
    try:
        out = subprocess.run(["peer", "channel", "getinfo", "-c", CHANNEL],
                             capture_output=True, text=True, timeout=15)
        txt = out.stdout + out.stderr
        if "Blockchain info:" in txt:
            raw = txt.split("Blockchain info:", 1)[1].strip().splitlines()[0]
            return json.loads(raw).get("height")
    except Exception:
        pass
    return None


def _access_log():
    try:
        payload = json.dumps({"function": "GetAccessLog", "Args": ["*"]})
        out = subprocess.run(["peer", "chaincode", "query", "-C", CHANNEL,
                              "-n", CC, "-c", payload],
                             capture_output=True, text=True, timeout=20)
        return json.loads(out.stdout.strip()) if out.stdout.strip() else []
    except Exception:
        return None


def render():
    ev = _get_json(f"{API}/demo/evidence")
    height = _peer_height()
    log = _access_log()

    print("\033[2J\033[H", end="")   # clear + home (terminal-agnostic)
    print(f"{HDR}{BAR}")
    print("   MedLedger — LIVE SYSTEM EVIDENCE   (exact paper stack)")
    print(f"{BAR}{RST}")

    if not ev:
        print(f"\n   {DEN}API not reachable on {API} — start the stack "
              f"(start-dev.sh --full){RST}\n")
        return

    ipfs = f"{OK}online (kubo){RST}" if ev.get("ipfsOnline") else f"{DEN}local fallback{RST}"
    print(f"\t{KEY}Ledger{RST} : {OK}{ev.get('ledger')}{RST}   |   "
          f"{KEY}MA-ABE{RST}: {ENC}{ev.get('abe')}{RST}   |   "
          f"{KEY}ABSA{RST}: {ev.get('absa')}")
    print(f"\t{KEY}IPFS{RST}   : {ipfs}    |   "
          f"{KEY}Fabric height{RST}: {OK}{height if height is not None else '?'}{RST}")

    print(f"\n{HDR}  -- MOST RECENT RECORD (what actually got stored) --{RST}")
    recs = ev.get("records") or []
    if not recs:
        print("     (no records yet — upload one in the web app)")
    else:
        r = recs[0]
        print(f"     {KEY}Title       {RST}: {r['title']}  ({r['category']})  "
              f"— patient {r['patient']}")
        print(f"     {KEY}Encryption  {RST}: MA-ABE / CP-ABE  (KEM + DEM hybrid)")
        print(f"     {KEY}Policy      {RST}: {ENC}{r['policy']}{RST}")
        print(f"     {KEY}Plaintext   {RST}: {r['plaintextBytes']} B "
              f"{DIM}(stays behind access control){RST}")
        print(f"     {KEY}On IPFS     {RST}: {OK}{r['cipherBytes']} B ENCRYPTED blob{RST}")
        print(f"     {KEY}Cipher bytes{RST}: {ENC}{r['cipherPreview']} …{RST}  "
              f"{DIM}← unreadable without the ABE key{RST}")
        print(f"     {KEY}IPFS CID    {RST}: {r['ipfsCid']}")
        print(f"     {KEY}On-chain tx {RST}: {r['txHash'][:48]}…  (block #{r['blockNumber']})")

    print(f"\n{HDR}  -- ON-CHAIN ACCESS CONTROL (patient consent gate) --{RST}")
    if log is None:
        print("     (querying chaincode…)")
    elif not log:
        print(f"     {DIM}(no access events yet — request/grant in the app){RST}")
    else:
        for e in log[-5:]:
            dec = e.get("decision", "?")
            col = OK if dec == "ALLOW" else DEN
            print(f"     {col}[{dec:5}]{RST} {e.get('requester','?'):<22} "
                  f":: {e.get('reason','')}")

    print(f"\n{DIM}  IPFS proof (run live):{RST}  ipfs cat <CID> | xxd | head   ·   "
          f"ipfs block stat <CID>")
    print(f"{DIM}  refreshing every 3s — Ctrl+C to stop{RST}")


if __name__ == "__main__":
    try:
        while True:
            render()
            if ONCE:
                break
            time.sleep(3)
    except KeyboardInterrupt:
        pass
