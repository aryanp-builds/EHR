#!/usr/bin/env bash
#
# Start the whole MedLedger stack for local development:
#   • REST API bridge (ehr-system, real MA-ABE + IPFS + ledger)  → http://localhost:8000
#   • Next.js frontend                                            → http://localhost:3000
#
# Usage:
#   bash start-dev.sh             local hash-chained ledger (fast, default)
#   bash start-dev.sh --fabric    REAL Fabric ledger + Ursa ABSA  (Python MA-ABE)
#   bash start-dev.sh --full      EXACT paper stack: Fabric + Ursa + OpenABE + IPFS
#                                 (run `bash ehr-system/scripts/finish_fabric.sh` first;
#                                  --full also needs scripts/setup_openabe.sh built)
#
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"

BACKEND_ENV=()
MODE="${1:-local}"
if [[ "$MODE" == "--fabric" || "$MODE" == "--full" ]]; then
  echo "[*] Sourcing Fabric peer env (org1) + selecting the real Fabric backend"
  # shellcheck disable=SC1091
  source "$ROOT/ehr-system/scripts/fabric_env_4org.sh"
  ABE=python
  if [[ "$MODE" == "--full" ]]; then
    # exact paper stack: also use the real OpenABE MA-ABE backend
    if [[ -x "$ROOT/ehr-system/.tools/openabe/cli/oabe_enc" ]]; then
      ABE=openabe
      echo "[*] Full mode: MA-ABE = real OpenABE"
    else
      echo "[!] --full requested but OpenABE isn't built; run scripts/setup_openabe.sh."
      echo "    Falling back to the Python MA-ABE backend (same behavior, slower)."
    fi
    if curl -s -m 2 -X POST http://127.0.0.1:5001/api/v0/version >/dev/null 2>&1; then
      echo "[*] Full mode: IPFS = live kubo node on :5001"
    else
      echo "[!] No kubo IPFS on :5001; using the local content-addressed store."
    fi
  fi
  BACKEND_ENV=(LEDGER_BACKEND=fabric ABSA_BACKEND=ursa "ABE_BACKEND=$ABE")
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
