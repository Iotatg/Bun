#!/usr/bin/env bash
# Start the AERA site with the Pano language runtime.
set -euo pipefail
cd "$(dirname "$0")"
SCRIPT_DIR="$(pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
if [ -d "$REPO_ROOT/pano" ] && [ -f "$REPO_ROOT/pano/__init__.py" ]; then
  PANO_SRC="${PANO_SRC:-$REPO_ROOT}"
else
  PANO_SRC="${PANO_SRC:-/root/work/pano-src/pano}"
fi
exec env PYTHONPATH="$PANO_SRC${PYTHONPATH:+:$PYTHONPATH}" python3 -m pano server.pn "$@"
