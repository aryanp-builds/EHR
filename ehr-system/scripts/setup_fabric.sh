#!/usr/bin/env bash
#
# Stand up the Hyperledger Fabric test network and deploy the EHR chaincode.
#
# Prerequisites (one-time, require your password):
#     sudo usermod -aG docker $USER      # then log out/in, or run: newgrp docker
#     sudo apt-get update && sudo apt-get install -y docker-compose-plugin
#
# Then run:   bash scripts/setup_fabric.sh
#
# This script:
#   1. downloads fabric-samples + Fabric binaries/images (first run only),
#   2. starts the test network with a channel "mychannel",
#   3. deploys the Go chaincode in chaincode/ehr as "ehr".
#
set -euo pipefail

PROJ_DIR="$(cd "$(dirname "$0")/.." && pwd)"
TOOLS_DIR="$PROJ_DIR/.tools"
FABRIC_VERSION="${FABRIC_VERSION:-2.5.9}"
CA_VERSION="${CA_VERSION:-1.5.12}"

mkdir -p "$TOOLS_DIR"
cd "$TOOLS_DIR"

# --- sanity: docker usable? --------------------------------------------------
if ! docker info >/dev/null 2>&1; then
  echo "[!] Docker is not usable by this user."
  echo "    Run:  sudo usermod -aG docker \$USER   then log out/in (or: newgrp docker)"
  exit 1
fi
if ! docker compose version >/dev/null 2>&1; then
  echo "[!] 'docker compose' plugin missing."
  echo "    Run:  sudo apt-get install -y docker-compose-plugin"
  exit 1
fi

# --- fetch fabric-samples + binaries + images (idempotent) -------------------
if [ ! -f install-fabric.sh ]; then
  curl -sSL https://raw.githubusercontent.com/hyperledger/fabric/main/scripts/install-fabric.sh -o install-fabric.sh
  chmod +x install-fabric.sh
fi
# Binaries + samples first (need only curl/git, no Docker) — safe to pre-stage.
if [ ! -d fabric-samples ]; then
  echo "[+] Downloading Fabric $FABRIC_VERSION binaries + samples..."
  ./install-fabric.sh --fabric-version "$FABRIC_VERSION" --ca-version "$CA_VERSION" binary samples
fi
# Docker images (need Docker) — always run; install-fabric skips images already present.
echo "[+] Pulling Fabric $FABRIC_VERSION Docker images (if not present)..."
./install-fabric.sh --fabric-version "$FABRIC_VERSION" --ca-version "$CA_VERSION" docker

export PATH="$TOOLS_DIR/fabric-samples/bin:$PATH"
export FABRIC_CFG_PATH="$TOOLS_DIR/fabric-samples/config"
cd fabric-samples/test-network

# --- (re)start network + channel --------------------------------------------
echo "[+] Restarting test network with channel 'mychannel'..."
./network.sh down
./network.sh up createChannel -c mychannel -ca

# --- deploy the EHR chaincode -----------------------------------------------
echo "[+] Deploying EHR chaincode..."
./network.sh deployCC -c mychannel \
  -ccn ehr \
  -ccp "$PROJ_DIR/chaincode/ehr" \
  -ccl go

echo
echo "[✓] Fabric is up and the 'ehr' chaincode is deployed."
echo "    Source the org env, then run the Python driver against it:"
echo "        source scripts/fabric_env.sh org1"
echo "        python -m ehr.app.workflow --backend fabric"
