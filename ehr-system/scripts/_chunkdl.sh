#!/usr/bin/env bash
# Resumable chunked downloader for flaky links (follows redirects, verifies size).
#   _chunkdl.sh URL OUT TOTAL_BYTES
# Downloads in 4 MiB ranges, retrying each chunk; assembles OUT when complete.
# Safe to re-run: completed part files are kept and skipped.
set -uo pipefail
URL="$1"; OUT="$2"; TOTAL="$3"; CHUNK=4194304
d="${OUT}.parts"; mkdir -p "$d"
nchunks=$(( (TOTAL + CHUNK - 1) / CHUNK ))
start=0; idx=0
while [ "$start" -lt "$TOTAL" ]; do
  end=$((start+CHUNK-1)); [ "$end" -ge "$TOTAL" ] && end=$((TOTAL-1))
  want=$((end-start+1)); pf="$d/p$(printf %04d "$idx")"
  for _ in $(seq 1 200); do
    got=$(stat -c%s "$pf" 2>/dev/null || echo 0); [ "$got" -eq "$want" ] && break
    timeout 45 curl -sSL -C - -r "${start}-${end}" -o "$pf" "$URL" >/dev/null 2>&1 || \
    timeout 45 curl -sSL -r "${start}-${end}" -o "$pf" "$URL" >/dev/null 2>&1
  done
  got=$(stat -c%s "$pf" 2>/dev/null || echo 0)
  echo "chunk $((idx+1))/$nchunks: $got/$want"
  [ "$got" -ne "$want" ] && { echo "FAIL at chunk $idx (network too slow/unstable)"; exit 1; }
  start=$((end+1)); idx=$((idx+1))
done
cat "$d"/p* > "$OUT" && rm -rf "$d"
echo "DONE $(stat -c%s "$OUT") bytes -> $OUT"
