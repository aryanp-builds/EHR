#!/usr/bin/env bash
# Block-size sweep on the 4-org network: for each MaxMessageCount in 5/10/15/20,
# rebuild the network (fresh ledger) and run a Caliper benchmark at a fixed send
# rate; record throughput + latency.
set -uo pipefail
EHR=/home/aryan/EHR/ehr-system
NET=$EHR/fabric-4org
CAL=$EHR/caliper
CFG=$NET/configtx.yaml
RES=$EHR/results/caliper_blocksize.txt
export NVM_DIR="$HOME/.nvm"; source "$NVM_DIR/nvm.sh"; nvm use 20 >/dev/null 2>&1
: > "$RES"

for bs in 5 10 15 20; do
  echo ">>> block size $bs: rebuilding 4-org network with a fresh ledger"
  sed -i "s/MaxMessageCount: [0-9]*/MaxMessageCount: $bs/" "$CFG"
  # fresh ledger each run so the block size actually applies
  docker compose -f "$NET/docker-compose.yaml" down --volumes >/dev/null 2>&1 || true
  docker rm -f ehr_ccaas_4org >/dev/null 2>&1 || true
  rm -rf "$NET/channel-artifacts"
  bash "$NET/net4org.sh" up      > /tmp/fab_bs_$bs.log 2>&1
  bash "$NET/deploy_cc.sh"       >> /tmp/fab_bs_$bs.log 2>&1
  if ! docker ps --format '{{.Names}}' | grep -q ehr_ccaas_4org; then
    echo "BS=$bs REBUILD-FAILED" >> "$RES"; continue
  fi
  cat > /tmp/bc_bs.yaml <<EOF
test:
  name: bs-$bs
  workers:
    number: 20
  rounds:
    - label: bs-$bs
      txDuration: 25
      rateControl: { type: fixed-rate, opts: { tps: 500 } }
      workload: { module: workload/registerEHR.js }
EOF
  (cd "$CAL" && npx caliper launch manager --caliper-workspace ./ \
     --caliper-benchconfig /tmp/bc_bs.yaml \
     --caliper-networkconfig networkconfig.yaml > /tmp/cal_bs_$bs.log 2>&1)
  line=$(grep -E "^\| bs-$bs" /tmp/cal_bs_$bs.log | sed -r "s/\x1b\[[0-9;]*m//g" | head -1)
  echo "BS=$bs ${line:-NO-RESULT}" >> "$RES"
done

# leave the config back at the default 10
sed -i "s/MaxMessageCount: [0-9]*/MaxMessageCount: 10/" "$CFG"
echo DONE >> "$RES"
