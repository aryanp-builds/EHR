#!/usr/bin/env bash
#
# Live "System Evidence" panel for the demo video (no voiceover needed).
# Put this terminal beside the browser while recording: as you upload records
# and grant/revoke consent in the web app, this board updates to PROVE, on
# camera, that data is encrypted, where it is stored (IPFS CID), and that the
# pointer + access decisions are on the Hyperledger Fabric ledger.
#
#   bash scripts/demo-evidence.sh          # live, refreshes every 3s
#   bash scripts/demo-evidence.sh --once   # render a single frame and exit
#
# Thin wrapper: source the Fabric peer env (so `peer` queries work), then run
# the Python renderer.
PROJ_DIR="$(cd "$(dirname "$0")/.." && pwd)"

# source the Fabric peer env so `peer channel getinfo` / `peer chaincode query`
# work; harmless if Fabric isn't configured (the board just shows '?').
source "$PROJ_DIR/scripts/fabric_env_4org.sh" org1 >/dev/null 2>&1 || true

PY="$PROJ_DIR/.venv/bin/python"
[[ -x "$PY" ]] || PY=python3
exec "$PY" "$PROJ_DIR/scripts/demo_evidence.py" "$@"
