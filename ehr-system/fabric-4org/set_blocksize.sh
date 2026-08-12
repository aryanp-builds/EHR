#!/usr/bin/env bash
#
# Change the LIVE channel's orderer block size (BatchSize.MaxMessageCount) with a
# config-update transaction — no network rebuild, no ledger wipe (~2-3 s).
#
#   bash set_blocksize.sh <N>       # e.g. 5, 10, 15, 20
#
set -uo pipefail
NEW="${1:?usage: set_blocksize.sh <max_message_count>}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"           # ehr-system
# shellcheck disable=SC1091
source "$HERE/scripts/fabric_env_4org.sh" org1 >/dev/null 2>&1
ORD_ADMIN="$HERE/fabric-4org/organizations/ordererOrganizations/example.com/users/Admin@example.com/msp"
ORD="-o localhost:7050 --ordererTLSHostnameOverride orderer.example.com --tls --cafile $ORDERER_CA"

W=$(mktemp -d); trap 'rm -rf "$W"' EXIT; cd "$W"

peer channel fetch config cfg.pb $ORD -c mychannel >/dev/null 2>&1
configtxlator proto_decode --input cfg.pb --type common.Block \
  | jq '.data.data[0].payload.data.config' > config.json
jq "(.channel_group.groups.Orderer.values.BatchSize.value.max_message_count) = $NEW" config.json > mod.json

configtxlator proto_encode --input config.json --type common.Config --output config.pb
configtxlator proto_encode --input mod.json    --type common.Config --output mod.pb
if ! configtxlator compute_update --channel_id mychannel \
       --original config.pb --updated mod.pb --output delta.pb 2>/dev/null; then
  echo "block size already $NEW"; exit 0
fi
configtxlator proto_decode --input delta.pb --type common.ConfigUpdate > delta.json
printf '{"payload":{"header":{"channel_header":{"channel_id":"mychannel","type":2}},"data":{"config_update":%s}}}' \
  "$(cat delta.json)" > env.json
configtxlator proto_encode --input env.json --type common.Envelope --output env.pb

# BatchSize lives in the Orderer group, so the update is signed by the orderer org admin.
CORE_PEER_LOCALMSPID=OrdererMSP CORE_PEER_MSPCONFIGPATH="$ORD_ADMIN" \
  peer channel update -f env.pb -c mychannel $ORD >/dev/null 2>&1

# verify the new block size is actually committed before returning
for _ in $(seq 1 15); do
  sleep 1
  peer channel fetch config chk.pb $ORD -c mychannel >/dev/null 2>&1
  cur=$(configtxlator proto_decode --input chk.pb --type common.Block \
        | jq '.data.data[0].payload.data.config.channel_group.groups.Orderer.values.BatchSize.value.max_message_count')
  [ "$cur" = "$NEW" ] && { echo "block size now $NEW"; exit 0; }
done
echo "WARN: block size still $cur after update (wanted $NEW)"; exit 1
