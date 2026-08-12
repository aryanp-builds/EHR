#!/usr/bin/env bash
#
# Run ALL crypto performance tests and write a single report with graphs.
# Run this after changing any encryption method to compare and pick the best.
#
#   bash crypto-perf.sh            # full run
#   bash crypto-perf.sh --quick    # faster (fewer repeats / smaller sizes)
#
# Output:  docs/reports/CRYPTO-PERFORMANCE-TEST-REPORT.docx  (Word, results only)
#          docs/reports/CRYPTO-PERFORMANCE.pdf / .html
#
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT/ehr-system"

PY="$ROOT/ehr-system/.venv/bin/python"
[[ -x "$PY" ]] || PY=python3

# If the real 4-org Fabric network is up, source its env so the blockchain test
# can measure REAL on-chain writes. Harmless when the network is down (that test
# then reports SKIPPED instead of a stand-in number).
if docker ps --format '{{.Names}}' 2>/dev/null | grep -q '^ehr_ccaas_4org$'; then
  # shellcheck disable=SC1091
  source "$ROOT/ehr-system/scripts/fabric_env_4org.sh" org1 >/dev/null 2>&1 || true
  echo "[*] 4-org Fabric network is UP — the blockchain test will measure real on-chain writes."
else
  echo "[*] 4-org Fabric network is DOWN — the blockchain test will be SKIPPED (crypto tests are unaffected)."
fi

# Optional: --blocksize runs the slow block-size + communication-overhead sweep
# first (rebuilds the network at block sizes 5/10/15/20, ~20-30 min), then the report.
if [[ " $* " == *" --blocksize "* ]]; then
  echo "[*] Block-size sweep requested — rebuilding the network at block sizes 5/10/15/20 (~20-30 min)…"
  PYTHONPATH="$ROOT/ehr-system" "$PY" -m benchmarks.blocksize_sweep || true
  # re-source the env (the sweep left the network up at the default block size)
  source "$ROOT/ehr-system/scripts/fabric_env_4org.sh" org1 >/dev/null 2>&1 || true
fi

echo "[*] Running crypto performance evaluation (real paper stack: OpenABE, Ursa, Paillier, BGW)…"
PYTHONPATH="$ROOT/ehr-system" "$PY" -m benchmarks.perf_eval "${@/--blocksize/}"

echo
echo "[✓] Word report: $ROOT/docs/reports/CRYPTO-PERFORMANCE-TEST-REPORT.docx"
echo "    (also: docs/reports/CRYPTO-PERFORMANCE.pdf and .html)"
