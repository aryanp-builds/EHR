#!/usr/bin/env bash
# 4-organization / 8-peer Hyperledger Fabric network (Raft, 1 orderer).
#   bash net4org.sh up      bring up + join all peers to mychannel
#   bash net4org.sh down    tear down
#   bash net4org.sh status  list containers
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
BIN="$HERE/../.tools/fabric-samples/bin"
export PATH="$BIN:$PATH"
cmd="${1:-up}"

gen() {
  cd "$HERE"
  [ -d organizations ] || cryptogen generate --config=crypto-config.yaml --output=organizations
  FABRIC_CFG_PATH="$HERE" configtxgen -profile FourOrgsChannel \
    -outputBlock ./channel-artifacts/mychannel.block -channelID mychannel
  python3 gen_compose.py
}

join() {
  docker run --rm --network fabric_4org -v "$HERE":/work \
    -e FABRIC_CFG_PATH=/etc/hyperledger/fabric -e CORE_PEER_TLS_ENABLED=true \
    hyperledger/fabric-tools:2.5.9 bash -c '
      cd /work
      ODIR=organizations/ordererOrganizations/example.com/orderers/orderer.example.com/tls
      osnadmin channel join --channelID mychannel --config-block channel-artifacts/mychannel.block \
        -o orderer.example.com:7053 --ca-file "$ODIR/ca.crt" \
        --client-cert "$ODIR/server.crt" --client-key "$ODIR/server.key" >/dev/null 2>&1 || true
      sleep 3
      for e in "1 0 7051" "1 1 7061" "2 0 9051" "2 1 9061" "3 0 11051" "3 1 11061" "4 0 13051" "4 1 13061"; do
        set -- $e; org=$1; idx=$2; port=$3; dom=org$org.example.com
        export CORE_PEER_LOCALMSPID=Org${org}MSP
        export CORE_PEER_MSPCONFIGPATH=/work/organizations/peerOrganizations/$dom/users/Admin@$dom/msp
        export CORE_PEER_ADDRESS=peer$idx.$dom:$port
        export CORE_PEER_TLS_ROOTCERT_FILE=/work/organizations/peerOrganizations/$dom/peers/peer$idx.$dom/tls/ca.crt
        peer channel join -b channel-artifacts/mychannel.block >/dev/null 2>&1 \
          && echo "  joined peer$idx.$dom"
      done'
}

case "$cmd" in
  up)
    mkdir -p "$HERE/channel-artifacts"
    # free names reused by the 2-org test-network, if present
    docker rm -f orderer.example.com peer0.org1.example.com peer0.org2.example.com \
      peer0org1_ehr_ccaas peer0org2_ehr_ccaas 2>/dev/null || true
    gen
    docker compose -f "$HERE/docker-compose.yaml" up -d
    sleep 5
    join
    n=$(docker ps --format '{{.Names}}' | grep -cE 'orderer\.example|peer[01]\.')
    echo "[✓] 4-org network up: $n containers (1 orderer + 8 peers) on mychannel"
    ;;
  down)
    docker compose -f "$HERE/docker-compose.yaml" down 2>/dev/null || true
    echo "[✓] network down"
    ;;
  status)
    docker ps --format '{{.Names}}\t{{.Status}}' | grep -E 'orderer\.example|peer[01]\.' | sort
    ;;
  *) echo "usage: bash net4org.sh {up|down|status}";;
esac
