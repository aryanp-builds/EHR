#!/usr/bin/env bash
# Source this to export the Fabric peer environment for the EHR Python driver.
#     source scripts/fabric_env.sh org1     # or org2
#
# It sets CORE_PEER_* and the orderer/peer TLS paths used by ehr.fabric.fabric_driver.
ORG="${1:-org1}"
PROJ_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TN="$PROJ_DIR/.tools/fabric-samples/test-network"

export PATH="$PROJ_DIR/.tools/fabric-samples/bin:$PATH"
export FABRIC_CFG_PATH="$PROJ_DIR/.tools/fabric-samples/config"
export CORE_PEER_TLS_ENABLED=true
export ORDERER_CA="$TN/organizations/ordererOrganizations/example.com/orderers/orderer.example.com/msp/tlscacerts/tlsca.example.com-cert.pem"
export ORDERER_ADDRESS="localhost:7050"

ORG1_TLS="$TN/organizations/peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt"
ORG2_TLS="$TN/organizations/peerOrganizations/org2.example.com/peers/peer0.org2.example.com/tls/ca.crt"

if [ "$ORG" = "org1" ]; then
  export CORE_PEER_LOCALMSPID=Org1MSP
  export CORE_PEER_MSPCONFIGPATH="$TN/organizations/peerOrganizations/org1.example.com/users/Admin@org1.example.com/msp"
  export CORE_PEER_ADDRESS=localhost:7051
  export CORE_PEER_TLS_ROOTCERT_FILE="$ORG1_TLS"
else
  export CORE_PEER_LOCALMSPID=Org2MSP
  export CORE_PEER_MSPCONFIGPATH="$TN/organizations/peerOrganizations/org2.example.com/users/Admin@org2.example.com/msp"
  export CORE_PEER_ADDRESS=localhost:9051
  export CORE_PEER_TLS_ROOTCERT_FILE="$ORG2_TLS"
fi

# Both peers for endorsement (2-org default policy).
export EHR_PEER_CONN="localhost:7051@${ORG1_TLS};localhost:9051@${ORG2_TLS}"
echo "[✓] Fabric env set for $ORG (peer=$CORE_PEER_ADDRESS)"
