# Caliper load-sweep harness

Hyperledger Caliper benchmarking for the `ehr` chaincode — measures
**transaction latency** (submit→commit) and **throughput** (committed tx/s)
under the agenda's sweep (concurrent clients × send rate × block size).

## Status
- ✅ Harness validated end-to-end (smoke test: 20 tx, 0 failed, avg latency
  0.87 s, throughput 9.2 TPS against the real Fabric network).
- ⏳ Full sweep deferred — the heavy run (thousands of committed tx) grows the
  Fabric ledger and needs more free disk than was available at setup time.

## One-time setup
Caliper needs Node 18–20 (the repo's default Node 24 is too new for its Fabric
SDK), so use nvm:
```bash
nvm install 20 && nvm use 20
cd ehr-system/caliper
npm install @hyperledger/caliper-cli@0.5.0
npx caliper bind --caliper-bind-sut fabric:2.2
```

## Run
Fabric test-network must be up (`bash ../scripts/finish_fabric.sh`).
```bash
nvm use 20
# smoke test (fast, validates connectivity)
npx caliper launch manager --caliper-workspace ./ \
  --caliper-benchconfig benchconfig-smoke.yaml \
  --caliper-networkconfig networkconfig.yaml

# full sweep (one pass)
npx caliper launch manager --caliper-workspace ./ \
  --caliper-benchconfig benchconfig-sweep.yaml \
  --caliper-networkconfig networkconfig.yaml
```
Results print as a table and are written to `report.html`.

## Sweeping all three variables
- **Send rate** (100/300/500/850 tps): the four rounds in `benchconfig-sweep.yaml`.
- **Concurrent clients** (10/50/100): edit `test.workers.number`, one run each.
- **Block size** (5/10/15/20 tx/block): set `Orderer.BatchSize.MaxMessageCount`
  in the test-network `configtx.yaml`, bring the network back up, then re-run.

## Files
- `networkconfig.yaml` — points Caliper at the running test-network (Org1/User1).
- `workload/registerEHR.js` — submits `RegisterEHR` write transactions.
- `benchconfig-smoke.yaml` — connectivity check (2 workers, 20 tx @ 10 tps).
- `benchconfig-sweep.yaml` — the send-rate sweep.
