#!/usr/bin/env bash
# Point the EHR Fabric driver at the 4-org / 8-peer network (ehr-system/fabric-4org).
#   source scripts/fabric_env_4org.sh [org1|org2|org3|org4]   (default org1)
PROJ_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NET="$PROJ_DIR/fabric-4org"
ORD="$NET/organizations/ordererOrganizations/example.com"
ORG="${1:-org1}"
case "$ORG" in
  org1) PORT=7051;  MSPID=Org1MSP;;
  org2) PORT=9051;  MSPID=Org2MSP;;
  org3) PORT=11051; MSPID=Org3MSP;;
  org4) PORT=13051; MSPID=Org4MSP;;
  *) ORG=org1; PORT=7051; MSPID=Org1MSP;;   # default to org1 for any other value
esac
PEERORG="$NET/organizations/peerOrganizations/$ORG.example.com"

export PATH="$PROJ_DIR/.tools/fabric-samples/bin:$PATH"
export FABRIC_CFG_PATH="$PROJ_DIR/.tools/fabric-samples/config"
export CORE_PEER_TLS_ENABLED=true

export ORDERER_ADDRESS="localhost:7050"
export ORDERER_CA="$ORD/orderers/orderer.example.com/msp/tlscacerts/tlsca.example.com-cert.pem"

export CORE_PEER_LOCALMSPID="$MSPID"
export CORE_PEER_MSPCONFIGPATH="$PEERORG/users/Admin@$ORG.example.com/msp"
export CORE_PEER_ADDRESS="localhost:$PORT"
export CORE_PEER_TLS_ROOTCERT_FILE="$PEERORG/peers/peer0.$ORG.example.com/tls/ca.crt"

export EHR_CHANNEL=mychannel
export EHR_CHAINCODE=ehr
# chaincode endorsement policy is OR(any 1 org), so one peer is enough
export EHR_PEER_CONN="localhost:$PORT@$CORE_PEER_TLS_ROOTCERT_FILE"

echo "[✓] Fabric env set for the 4-org network ($ORG @ localhost:$PORT, orderer @ localhost:7050)"
