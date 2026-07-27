#!/usr/bin/env bash
# The 2-org test-network was retired in favour of the 4-org / 8-peer network.
# This script now forwards to fabric_env_4org.sh so existing callers keep working.
#     source scripts/fabric_env.sh org1     # org1..org4
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/fabric_env_4org.sh" "${1:-org1}"
