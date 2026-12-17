#!/usr/bin/env bash
# Start the AERA site with the Bun language runtime.
set -euo pipefail
cd "$(dirname "$0")"
SCRIPT_DIR="$(pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
if [ -d "$REPO_ROOT/bun" ] && [ -f "$REPO_ROOT/bun/__init__.py" ]; then
  BUN_SRC="${BUN_SRC:-$REPO_ROOT}"
else
  BUN_SRC="${BUN_SRC:-/root/work/bun-src/bun}"
fi
exec env PYTHONPATH="$BUN_SRC${PYTHONPATH:+:$PYTHONPATH}" python3 -m bun server.bun "$@"
