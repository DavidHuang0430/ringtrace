#!/usr/bin/env bash
# One-command MVP run: generate the seeded stream, start local Meko if needed,
# compare baseline vs shared memory, and write traces.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
export MEKO_HOME="${MEKO_HOME:-/workspace/contextcon/meko-data}"
export PATH="${HOME}/.local/bin:${PATH}"
cd "$ROOT"
exec python3 -m ringtrace all "$@"
