#!/bin/sh
# Stable local entry point. Mandatory CI mode is enabled with REQUIRE_ALL=1.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"
exec python3 scripts/continuous_verify.py "$@"
