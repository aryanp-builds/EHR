#!/usr/bin/env bash
#
# Finish the Fabric setup once you're on a solid connection.
#
# Prereqs already handled this session:
#   * you're in the `docker` group (re-login once so this shell sees it)
#   * clock is NTP-synced
#   * .tools/fabric-samples/test-network was reconstructed file-by-file
#   * Compose plugin is being staged at ~/.docker/cli-plugins/docker-compose
#
# This script (idempotent, resumable):
#   1. resumes + extracts the Fabric binaries into .tools/fabric-samples/{bin,config}
#   2. ensures the Compose plugin is present
#   3. pulls the Fabric Docker images
#   4. brings up the test network (channel mychannel) and deploys the ehr chaincode
#
#   bash scripts/finish_fabric.sh
#
set -euo pipefail
PROJ="$(cd "$(dirname "$0")/.." && pwd)"
TOOLS="$PROJ/.tools"
DL="$TOOLS/fabric-dl"
FS="$TOOLS/fabric-samples"
FVER=2.5.9
BIN_URL="https://github.com/hyperledger/fabric/releases/download/v${FVER}/hyperledger-fabric-linux-amd64-${FVER}.tar.gz"
BIN_SIZE=116586206
COMPOSE_URL="https://github.com/docker/compose/releases/download/v5.3.1/docker-compose-linux-x86_64"
COMPOSE_SIZE=32564869

# --- 1. Fabric binaries (resume chunked, then extract) ----------------------
if [ ! -f "$FS/bin/peer" ]; then
  echo "[+] Ensuring Fabric binaries are downloaded..."
  /tmp/chunkdl.sh "$BIN_URL" "$DL/fabric-binaries.tar.gz" "$BIN_SIZE" 2>/dev/null || \
    bash "$PROJ/scripts/_chunkdl.sh" "$BIN_URL" "$DL/fabric-binaries.tar.gz" "$BIN_SIZE"
  echo "[+] Extracting binaries + config into fabric-samples..."
  tar -C "$FS" -xzf "$DL/fabric-binaries.tar.gz"   # yields bin/ and config/
fi
export PATH="$FS/bin:$PATH"
export FABRIC_CFG_PATH="$FS/config"
peer version | head -1

# --- 2. Compose plugin ------------------------------------------------------
if ! docker compose version >/dev/null 2>&1; then
  echo "[+] Ensuring Docker Compose plugin..."
  mkdir -p "$HOME/.docker/cli-plugins"
  [ -x "$HOME/.docker/cli-plugins/docker-compose" ] || \
    bash "$PROJ/scripts/_chunkdl.sh" "$COMPOSE_URL" "$HOME/.docker/cli-plugins/docker-compose" "$COMPOSE_SIZE"
  chmod +x "$HOME/.docker/cli-plugins/docker-compose"
fi

# --- 3. docker usable? ------------------------------------------------------
if ! docker info >/dev/null 2>&1; then
  echo "[!] Docker not usable by this shell. Re-login (you're in the docker group) and re-run."
  exit 1
fi

# --- 4. images ---------------------------------------------------------------
cd "$FS/test-network"
echo "[+] Pulling Fabric $FVER Docker images (large; resumes per layer)..."
for img in peer orderer ca tools ccenv baseos; do
  case $img in
    ca) docker pull "hyperledger/fabric-ca:1.5.12" || true ;;
    *)  docker pull "hyperledger/fabric-${img}:${FVER}" || true ;;
  esac
done
# The compose files reference :latest; pin latest to the 2.5.9 images we pulled
# (otherwise network.sh grabs fabric-*:latest = v3.x and warns about a version skew).
for img in peer orderer tools ccenv baseos; do
  docker tag "hyperledger/fabric-${img}:${FVER}" "hyperledger/fabric-${img}:latest" || true
done
docker tag hyperledger/fabric-ca:1.5.12 hyperledger/fabric-ca:latest || true

# --- 5. Docker-29 compatibility: pin the peer's Docker client API ------------
# Fabric-peer 2.5.9's embedded Docker client speaks an API older than Docker 29's
# minimum (1.44), which breaks the *peer-built* chaincode image ("broken pipe").
# We deploy the chaincode as a service (CCAAS) instead — the image is built by
# our (compatible) Docker CLI and the peer only dials the running container — so
# the peer never builds anything. (DOCKER_API_VERSION is still set for any other
# peer→docker calls.)
CFG="$FS/test-network/compose/compose-test-net.yaml"
grep -q "DOCKER_API_VERSION" "$CFG" || \
  sed -i '/- CORE_CHAINCODE_EXECUTETIMEOUT=300s/a\      - DOCKER_API_VERSION=1.44' "$CFG"

# --- 6. network up (cryptogen; -ca needs a separate fabric-ca-client binary) --
echo "[+] Starting test network + channel 'mychannel'..."
./network.sh down || true
./network.sh up createChannel -c mychannel -i "$FVER"

# --- 7. build the static chaincode binary for the CCAAS image ----------------
echo "[+] Building the static ehr chaincode binary..."
( cd "$PROJ/chaincode/ehr" && CGO_ENABLED=0 go build -mod=vendor -o ehrcc . )

# --- 8. deploy chaincode-as-a-service ----------------------------------------
echo "[+] Deploying the ehr chaincode (CCAAS)..."
./network.sh deployCCAAS -c mychannel -ccn ehr -ccp "$PROJ/chaincode/ehr" -ccl go

echo
echo "[✓] Fabric is up with the ehr chaincode (CCAAS). Now:"
echo "      source scripts/fabric_env.sh org1"
echo "      python -m ehr.app.workflow demo --backend fabric"
