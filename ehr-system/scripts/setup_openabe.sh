#!/usr/bin/env bash
#
# Build OpenABE (Zeutro) and its CLI tools for the MA-ABE "openabe" backend,
# patched to compile on a modern toolchain (Ubuntu 26.04 / gcc-15 / cmake-4).
# No sudo required (cmake is pip-installed; flex/bison must already be present).
#
#     bash scripts/setup_openabe.sh
#     python -m ehr.app.workflow demo --abe openabe
#
# Patches applied (all needed on gcc-15 / cmake-4):
#   * RELIC: CMAKE_POLICY_VERSION_MINIMUM=3.5 (cmake-4 dropped old policies),
#     X64/WSIZE=64 (vendored Makefile hardcoded ARM/32), ARITH=easy (no GMP),
#     gcc-15 error downgrades, and blake2 RLC_ALIGNME neutralised (array-align).
#   * gtest: CMAKE_POLICY_VERSION_MINIMUM=3.5.
#   * OpenABE: force-include <cstdint>/<stdexcept>/... (gcc-15 dropped transitive
#     includes) and local flex/bison symlinks.
#
set -euo pipefail
PROJ_DIR="$(cd "$(dirname "$0")/.." && pwd)"
TOOLS="$PROJ_DIR/.tools"
OABE="$TOOLS/openabe"
mkdir -p "$TOOLS"

# cmake (pip-provided is fine)
if ! command -v cmake >/dev/null 2>&1; then
  if [ -x "$PROJ_DIR/.venv/bin/cmake" ]; then export PATH="$PROJ_DIR/.venv/bin:$PATH";
  else pip install --user cmake; fi
fi
command -v flex  >/dev/null || { echo "[!] flex missing (need: apt install flex)";  exit 1; }
command -v bison >/dev/null || { echo "[!] bison missing (need: apt install bison)"; exit 1; }

[ -d "$OABE" ] || git clone --depth 1 https://github.com/zeutro/openabe.git "$OABE"
cd "$OABE"

# --- patch RELIC Makefile ---------------------------------------------------
RM=deps/relic/Makefile
sed -i 's|-DCMAKE_INSTALL_PREFIX:PATH=$(DEPS_INSTALL_ZROOT) -DOPSYS=$(RELIC_OS) -DARCH="ARM" -DWSIZE=32|-DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_INSTALL_PREFIX:PATH=$(DEPS_INSTALL_ZROOT) -DOPSYS=$(RELIC_OS) -DARCH="X64" -DWSIZE=64|g' "$RM"
sed -i 's|-Wno-incompatible-pointer-types-discards-qualifiers" cmake|-Wno-incompatible-pointer-types-discards-qualifiers -std=gnu11 -Wno-error=implicit-function-declaration -Wno-error=implicit-int -Wno-error=incompatible-pointer-types -Wno-error=int-conversion" cmake|g' "$RM"
sed -i 's|-DBENCH=0 -DTESTS=0 -DARITH=gmp|-DBENCH=0 -DTESTS=0 -DARITH=easy|' "$RM"

# --- patch gtest cmake policy ----------------------------------------------
sed -i 's|cmake -DCMAKE_INSTALL_PREFIX:PATH=$(DEPS_INSTALL_ZROOT) ../googletest/|cmake -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_INSTALL_PREFIX:PATH=$(DEPS_INSTALL_ZROOT) ../googletest/|' deps/gtest/Makefile

# --- local flex/bison so OpenABE's src Makefile finds them ------------------
mkdir -p bin; ln -sf "$(command -v bison)" bin/bison; ln -sf "$(command -v flex)" bin/flex

# --- build deps: first pass extracts RELIC (fails on blake2), then patch ----
source ./env 2>/dev/null || true
make deps 2>/dev/null || true
BLAKE=deps/relic/relic-toolkit-0.5.0/src/md/blake2.h
if [ -f "$BLAKE" ]; then
  sed -i 's|#define RLC_ALIGNME(x)  __attribute__((aligned(x)))|#define RLC_ALIGNME(x)|' "$BLAKE"
  rm -f deps/relic/relic-toolkit-0.5.0/.built; rm -rf deps/relic/tmp*
  touch deps/relic/relic-toolkit-0.5.0          # keep patch (avoid re-extract)
  make -C deps/relic relic-toolkit-0.5.0/.built
fi
make deps            # openssl + gtest + (patched) relic

# --- build OpenABE library + CLI (force-include headers gcc-15 dropped) -----
export NO_DEPS=1
make CXX="g++ -include cstdint -include stdexcept -include string -include cstring -include cstdlib -include memory"

echo
ls cli/oabe_* && echo "[✓] OpenABE CLI built."
