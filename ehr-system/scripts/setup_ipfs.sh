#!/usr/bin/env bash
#
# Install kubo (go-ipfs), initialise a project-local repo, and start the daemon.
# No sudo required — the binary and repo live under .tools/.
#
#     bash scripts/setup_ipfs.sh
#     export IPFS_API=http://127.0.0.1:5001
#     python -m ehr.app.workflow demo      # now uses the real IPFS daemon
#
set -euo pipefail

PROJ_DIR="$(cd "$(dirname "$0")/.." && pwd)"
TOOLS="$PROJ_DIR/.tools"
KUBO_VERSION="${KUBO_VERSION:-v0.42.0}"
export IPFS_PATH="$TOOLS/ipfs-repo"

mkdir -p "$TOOLS"; cd "$TOOLS"

if [ ! -x "$TOOLS/kubo/ipfs" ]; then
  if [ ! -f kubo.tar.gz ] || ! gzip -t kubo.tar.gz 2>/dev/null; then
    echo "[+] Downloading kubo $KUBO_VERSION ..."
    curl -sSL -o kubo.tar.gz \
      "https://dist.ipfs.tech/kubo/${KUBO_VERSION}/kubo_${KUBO_VERSION}_linux-amd64.tar.gz"
  fi
  echo "[+] Extracting kubo ..."
  tar xzf kubo.tar.gz
fi

IPFS="$TOOLS/kubo/ipfs"
"$IPFS" --version

if [ ! -f "$IPFS_PATH/config" ]; then
  echo "[+] Initialising IPFS repo at $IPFS_PATH ..."
  "$IPFS" init --profile server
fi

if "$IPFS" --api=/ip4/127.0.0.1/tcp/5001 id >/dev/null 2>&1; then
  echo "[✓] IPFS daemon already running."
else
  echo "[+] Starting IPFS daemon (background, logs in $TOOLS/ipfs-daemon.log) ..."
  nohup "$IPFS" daemon > "$TOOLS/ipfs-daemon.log" 2>&1 &
  for i in $(seq 1 30); do
    sleep 1
    "$IPFS" --api=/ip4/127.0.0.1/tcp/5001 id >/dev/null 2>&1 && break
  done
fi

echo "[✓] IPFS is up. Set:  export IPFS_API=http://127.0.0.1:5001"
