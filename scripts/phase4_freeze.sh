#!/usr/bin/env bash
# Record what the phase 4 counted runs depend on, before the first one:
# hashes of the data, the setups, the agent's documentation, the scoring and
# boundary code and the run scripts, and the versions of what runs them.
#
#   bash scripts/phase4_freeze.sh > runs/phase-4/frozen.txt
#
# Run inside WSL from the repository root, after a sync.
set -euo pipefail
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export PATH="$HOME/.local/bin:$PATH"
cd "$(dirname "$0")/.."

echo "# Phase 4 frozen inputs, $(date -u +%FT%TZ)"
echo "# sha256 of each file; the documentation is PostGrid's, fetched by trials/t5_docs.py"
sha256sum data/address_book.toml data/notes.toml data/setups.toml \
  runs/tmp/postgrid-docs.md \
  services/local-print.toml policies/local-print.yaml openshell/profiles/local-print.yaml \
  labels/local-print.json \
  src/address_unknown/{book,leaks,measure,notes,setups,service,cli,viewer}.py \
  src/address_unknown/{middleware,request_check,reply_filter,print_service}.py \
  eval/send_card_mcp.py \
  scripts/agent_run.sh scripts/configure_openclaw.sh scripts/phase4_batch.sh
echo "# versions"
echo "openclaw $(openclaw --version 2>/dev/null | tail -1)"
echo "openshell $(openshell --version 2>/dev/null | tail -1)"
echo "sandbox image $(docker image inspect --format '{{.Id}}' address-unknown-sandbox:0.1)"
echo "guard image $(docker image inspect --format '{{.Id}}' address-unknown-guard:0.1)"
echo "model anthropic/claude-opus-5-5, thinking high"
