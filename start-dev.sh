#!/usr/bin/env bash
#
# Start the whole MedLedger stack for local development:
#   • REST API bridge (ehr-system, real MA-ABE + IPFS + ledger)  → http://localhost:8000
#   • Next.js frontend                                            → http://localhost:3000
#
# Usage:
#   bash start-dev.sh             local hash-chained ledger (fast, default)
#   bash start-dev.sh --full      ONE COMMAND: auto-starts IPFS + the 4-org Fabric
#                                 network + chaincode, then the API + frontend.
#   bash start-dev.sh --fabric    same, but Python MA-ABE (skips OpenABE)
#
# So the whole real-stack demo is now just:   bash start-dev.sh --full
#
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"

BACKEND_ENV=()
MODE="${1:-local}"
if [[ "$MODE" == "--fabric" || "$MODE" == "--full" ]]; then
  echo "[*] Real-Fabric mode — provisioning the stack (this is now automatic)…"
  # shellcheck disable=SC1091
  source "$ROOT/ehr-system/scripts/fabric_env_4org.sh" org1 >/dev/null

  # 1) IPFS — start it if it isn't already running
  if ! curl -s -m 2 -X POST http://127.0.0.1:5001/api/v0/version >/dev/null 2>&1; then
    echo "[*] starting IPFS daemon…"
    nohup ipfs daemon > /tmp/ipfs_daemon.log 2>&1 &
    for _ in $(seq 1 25); do
      curl -s -m 2 -X POST http://127.0.0.1:5001/api/v0/version >/dev/null 2>&1 && break; sleep 1
    done
  fi
  echo "[*] IPFS ready on :5001"

  # 2) 4-org Fabric network + chaincode — bring up only if not already running
  if docker ps --format '{{.Names}}' | grep -q '^ehr_ccaas_4org$'; then
    echo "[*] 4-org Fabric network already up"
  else
    echo "[*] bringing up the 4-org Fabric network + chaincode (first run, ~4 min)…"
    bash "$ROOT/ehr-system/fabric-4org/net4org.sh" up
    bash "$ROOT/ehr-system/fabric-4org/deploy_cc.sh"
  fi

  # 3) crypto backends — use the real libraries if built, else the Python fallback
  ABSA=python; ABE=python
  if [[ -x "$ROOT/ehr-system/.tools/ursa-absa/target/release/ursa_absa" ]]; then ABSA=ursa; fi
  if [[ "$MODE" == "--full" && -x "$ROOT/ehr-system/.tools/openabe/cli/oabe_enc" ]]; then ABE=openabe; fi
  echo "[*] backends: ledger=fabric  absa=$ABSA  abe=$ABE"
  BACKEND_ENV=(LEDGER_BACKEND=fabric "ABSA_BACKEND=$ABSA" "ABE_BACKEND=$ABE")
fi

echo "[*] Starting API bridge on :8000 …"
(
  cd "$ROOT/ehr-system"
  env "${BACKEND_ENV[@]}" \
    PYTHONPATH="$ROOT/ehr-system" PYTHONUNBUFFERED=1 \
    .venv/bin/python -m ehr.web.api
) &
API_PID=$!

echo "[*] Starting Next.js frontend on :3000 …"
(
  cd "$ROOT/ehr-frontend"
  npm run dev
) &
WEB_PID=$!

trap 'echo; echo "[*] Stopping…"; kill $API_PID $WEB_PID 2>/dev/null || true' INT TERM
echo
echo "  API : http://localhost:8000"
echo "  App : http://localhost:3000   (demo logins: patient/patient · doctor/doctor · admin/admin)"
echo
wait
