#!/usr/bin/env bash
# Build the middleware image from the locked runtime dependencies.
# Run inside WSL from the repository root.
set -euo pipefail
cd "$(dirname "$0")/.."

bash scripts/gen_proto.sh >/dev/null
mkdir -p build
uv export --frozen --no-dev --no-emit-project --quiet -o build/guard-requirements.txt
# No provenance attestation: it carries a timestamp, so every build would get a
# new image ID even from the same source, and the ID is how runs record the guard.
docker build --quiet --provenance=false -t address-unknown-guard:0.1 \
  -f openshell/guard/Dockerfile . >/dev/null
echo "built address-unknown-guard:0.1"
