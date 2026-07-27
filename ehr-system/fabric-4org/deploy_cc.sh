#!/usr/bin/env bash
# Deploy the ehr chaincode (CCAAS) across all 4 orgs on the 4-org network.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SEQ="${1:-1}"          # chaincode definition sequence

# build the ehrcc binary + CCAAS image if missing (self-sufficient on a fresh machine)
if ! docker image inspect ehr_ccaas_image:latest >/dev/null 2>&1; then
  echo "=== building ehrcc binary + CCAAS image ==="
  ( cd "$HERE/../chaincode/ehr" && CGO_ENABLED=0 go build -mod=vendor -o ehrcc . \
      && docker build -t ehr_ccaas_image:latest . )
fi
TOOLS="hyperledger/fabric-tools:2.5.9"
RUN="docker run --rm --network fabric_4org -v $HERE:/work -e FABRIC_CFG_PATH=/etc/hyperledger/fabric -e CORE_PEER_TLS_ENABLED=true $TOOLS bash -c"

# 1) build the CCAAS package MANUALLY (tar), since --lang ccaas isn't supported
rm -rf "$HERE/pkg" "$HERE/ehr.tar.gz"
mkdir -p "$HERE/pkg"
echo '{ "address": "ehr_ccaas_4org:9999", "dial_timeout": "10s", "tls_required": false }' > "$HERE/pkg/connection.json"
tar -C "$HERE/pkg" -czf "$HERE/pkg/code.tar.gz" connection.json
echo '{ "type": "ccaas", "label": "ehr_1.0" }' > "$HERE/pkg/metadata.json"
tar -C "$HERE/pkg" -czf "$HERE/ehr.tar.gz" metadata.json code.tar.gz
echo "=== packaged ehr.tar.gz ($(stat -c%s "$HERE/ehr.tar.gz") bytes) ==="

echo "=== install on one peer per org ==="
$RUN '
  cd /work
  PKGID=$(peer lifecycle chaincode calculatepackageid ehr.tar.gz)
  echo "$PKGID" > /work/pkgid.txt
  echo "PACKAGE_ID=$PKGID"
  for e in "1 7051" "2 9051" "3 11051" "4 13051"; do
    set -- $e; org=$1; port=$2; dom=org$org.example.com
    export CORE_PEER_LOCALMSPID=Org${org}MSP
    export CORE_PEER_MSPCONFIGPATH=/work/organizations/peerOrganizations/$dom/users/Admin@$dom/msp
    export CORE_PEER_TLS_ROOTCERT_FILE=/work/organizations/peerOrganizations/$dom/peers/peer0.$dom/tls/ca.crt
    export CORE_PEER_ADDRESS=peer0.$dom:$port
    peer lifecycle chaincode install ehr.tar.gz >/dev/null 2>&1 && echo "  installed on peer0.$dom"
  done
'
PKGID=$(cat "$HERE/pkgid.txt")
echo "package id: $PKGID"

# 2) (re)start the CCAAS chaincode container with the correct package id
docker rm -f ehr_ccaas_4org >/dev/null 2>&1 || true
docker run -d --name ehr_ccaas_4org --network fabric_4org \
  -e CHAINCODE_ID="$PKGID" -e CHAINCODE_SERVER_ADDRESS=0.0.0.0:9999 \
  ehr_ccaas_image:latest >/dev/null
echo "=== chaincode container ehr_ccaas_4org started ==="
sleep 3

# 3) approve for all 4 orgs, then commit
echo "=== approve (seq $SEQ) on 4 orgs + commit ==="
POL="OR('Org1MSP.peer','Org2MSP.peer','Org3MSP.peer','Org4MSP.peer')"
$RUN "
  cd /work
  PKGID=\$(cat /work/pkgid.txt)
  ORDCA=/work/organizations/ordererOrganizations/example.com/orderers/orderer.example.com/msp/tlscacerts/tlsca.example.com-cert.pem
  for e in '1 7051' '2 9051' '3 11051' '4 13051'; do
    set -- \$e; org=\$1; port=\$2; dom=org\$org.example.com
    export CORE_PEER_LOCALMSPID=Org\${org}MSP
    export CORE_PEER_MSPCONFIGPATH=/work/organizations/peerOrganizations/\$dom/users/Admin@\$dom/msp
    export CORE_PEER_TLS_ROOTCERT_FILE=/work/organizations/peerOrganizations/\$dom/peers/peer0.\$dom/tls/ca.crt
    export CORE_PEER_ADDRESS=peer0.\$dom:\$port
    peer lifecycle chaincode approveformyorg -o orderer.example.com:7050 \
      --ordererTLSHostnameOverride orderer.example.com --tls --cafile \"\$ORDCA\" \
      --channelID mychannel --name ehr --version 1.0 --package-id \"\$PKGID\" \
      --sequence $SEQ --signature-policy \"$POL\" >/dev/null 2>&1 && echo \"  approved by Org\$org\"
  done
  export CORE_PEER_LOCALMSPID=Org1MSP
  export CORE_PEER_MSPCONFIGPATH=/work/organizations/peerOrganizations/org1.example.com/users/Admin@org1.example.com/msp
  export CORE_PEER_ADDRESS=peer0.org1.example.com:7051
  peer lifecycle chaincode commit -o orderer.example.com:7050 \
    --ordererTLSHostnameOverride orderer.example.com --tls --cafile \"\$ORDCA\" \
    --channelID mychannel --name ehr --version 1.0 --sequence $SEQ --signature-policy \"$POL\" \
    --peerAddresses peer0.org1.example.com:7051 --tlsRootCertFiles /work/organizations/peerOrganizations/org1.example.com/peers/peer0.org1.example.com/tls/ca.crt \
    --peerAddresses peer0.org2.example.com:9051 --tlsRootCertFiles /work/organizations/peerOrganizations/org2.example.com/peers/peer0.org2.example.com/tls/ca.crt \
    --peerAddresses peer0.org3.example.com:11051 --tlsRootCertFiles /work/organizations/peerOrganizations/org3.example.com/peers/peer0.org3.example.com/tls/ca.crt \
    2>&1 | tail -1
"
echo "=== done ==="
