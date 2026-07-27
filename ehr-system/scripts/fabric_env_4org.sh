#!/usr/bin/env bash
# Source this to point the EHR Fabric driver at the 4-org / 8-peer network
# (ehr-system/fabric-4org). Connects through Org1's peer0 on localhost.
PROJ_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NET="$PROJ_DIR/fabric-4org"
ORG1="$NET/organizations/peerOrganizations/org1.example.com"
ORD="$NET/organizations/ordererOrganizations/example.com"

export PATH="$PROJ_DIR/.tools/fabric-samples/bin:$PATH"
export FABRIC_CFG_PATH="$PROJ_DIR/.tools/fabric-samples/config"
export CORE_PEER_TLS_ENABLED=true

export ORDERER_ADDRESS="localhost:7050"
export ORDERER_CA="$ORD/orderers/orderer.example.com/msp/tlscacerts/tlsca.example.com-cert.pem"

export CORE_PEER_LOCALMSPID=Org1MSP
export CORE_PEER_MSPCONFIGPATH="$ORG1/users/Admin@org1.example.com/msp"
export CORE_PEER_ADDRESS="localhost:7051"
export CORE_PEER_TLS_ROOTCERT_FILE="$ORG1/peers/peer0.org1.example.com/tls/ca.crt"

export EHR_CHANNEL=mychannel
export EHR_CHAINCODE=ehr
# endorsement peer(s); the chaincode policy is OR(any 1 org), so Org1 is enough
export EHR_PEER_CONN="localhost:7051@$ORG1/peers/peer0.org1.example.com/tls/ca.crt"

echo "[✓] Fabric env set for the 4-org network (Org1 @ localhost:7051, orderer @ localhost:7050)"
