#!/usr/bin/env bash
# Block-size sweep: for each MaxMessageCount in 5/10/15/20, rebuild the network
# and run a Caliper benchmark at a fixed high send rate; record throughput +
# latency. Each rebuild resets the ledger so runs are comparable.
set -uo pipefail
EHR=/home/aryan/EHR/ehr-system
TN=$EHR/.tools/fabric-samples/test-network
CAL=$EHR/caliper
RES=$EHR/results/caliper_blocksize.txt
export NVM_DIR="$HOME/.nvm"; source "$NVM_DIR/nvm.sh"; nvm use 20 >/dev/null 2>&1
: > "$RES"

for bs in 5 10 15 20; do
  echo ">>> block size $bs: tearing down + rebuilding"
  (cd "$TN" && ./network.sh down >/dev/null 2>&1)
  docker rm -f peer0org1_ehr_ccaas peer0org2_ehr_ccaas >/dev/null 2>&1 || true
  sed -i "s/MaxMessageCount: [0-9]*/MaxMessageCount: $bs/" "$TN/configtx/configtx.yaml"
  bash "$EHR/scripts/finish_fabric.sh" > /tmp/fab_bs_$bs.log 2>&1
  if ! docker ps --format '{{.Names}}' | grep -q ehr_ccaas; then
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

# leave the config back at the default 10 for future bring-ups
sed -i "s/MaxMessageCount: [0-9]*/MaxMessageCount: 10/" "$TN/configtx/configtx.yaml"
echo DONE >> "$RES"
