#!/usr/bin/env bash
#
# Build the Hyperledger Ursa BLS shim used by the ABSA "ursa" backend.
# No sudo required. Installs Rust (userspace) if missing, then builds the crate.
#
#     bash scripts/setup_ursa.sh
#     python -m ehr.app.workflow demo --absa ursa
#
set -euo pipefail
PROJ_DIR="$(cd "$(dirname "$0")/.." && pwd)"

if ! command -v cargo >/dev/null 2>&1; then
  if [ -f "$HOME/.cargo/env" ]; then
    source "$HOME/.cargo/env"
  else
    echo "[+] Installing Rust (userspace rustup)..."
    curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
    source "$HOME/.cargo/env"
  fi
fi

echo "[+] Building ursa-absa (Ursa 0.3.7, bls_bn254 feature)..."
cd "$PROJ_DIR/.tools/ursa-absa"
cargo build --release
echo "[✓] Built: $PROJ_DIR/.tools/ursa-absa/target/release/ursa_absa"
