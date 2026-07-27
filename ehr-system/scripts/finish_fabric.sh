#!/usr/bin/env bash
#
# The 2-org test-network was retired in favour of the 4-org / 8-peer network.
# This script now brings up that network + deploys the ehr chaincode, so the
# old command `bash scripts/finish_fabric.sh` keeps working.
#
#   Prereq: Docker access
#     sudo setfacl -m u:$USER:rw /var/run/docker.sock
#
set -uo pipefail
PROJ="$(cd "$(dirname "$0")/.." && pwd)"
NET="$PROJ/fabric-4org"

echo "[*] Bringing up the 4-org / 8-peer network..."
bash "$NET/net4org.sh" up
echo "[*] Deploying the ehr chaincode across all 4 orgs..."
bash "$NET/deploy_cc.sh"
echo "[✓] 4-org network is up with the ehr chaincode. Now:"
echo "      source scripts/fabric_env_4org.sh org1"
echo "      python -m ehr.web.api        # or: bash start-dev.sh --full"
