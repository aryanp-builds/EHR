#!/usr/bin/env bash
#
# The 2-org test-network was retired in favour of the 4-org / 8-peer network.
# This now brings up that network + deploys the ehr chaincode.
#
# Prerequisite (one-time): Docker access
#     sudo setfacl -m u:$USER:rw /var/run/docker.sock
#
set -uo pipefail
PROJ_DIR="$(cd "$(dirname "$0")/.." && pwd)"
bash "$PROJ_DIR/fabric-4org/net4org.sh" up
bash "$PROJ_DIR/fabric-4org/deploy_cc.sh"
echo "[✓] 4-org network up with the ehr chaincode."
