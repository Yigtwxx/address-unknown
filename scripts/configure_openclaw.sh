#!/usr/bin/env bash
# Point the OpenClaw agent at an Address Unknown sandbox and shut every door
# around it. Makes no model call and no print request.
#
#   bash scripts/configure_openclaw.sh [service]     default: local-print
#
# - every tool runs in the OpenShell sandbox (mode all), with the service's
#   policy and one provider per person;
# - only sandboxed file and command tools are allowed: no web, browser,
#   GitHub, messaging, sessions or gateway tools, which run on the host;
# - elevated exec, which leaves the sandbox, is off.
# Run inside WSL from the repository root, after `address-unknown load`.
set -euo pipefail
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export PATH="$HOME/.local/bin:$PATH"
cd "$(dirname "$0")/.."

service="${1:-local-print}"
repo=$(pwd)
providers=$(uv run address-unknown providers --service "$service" \
  | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read().split()))')

batch=$(mktemp)
trap 'rm -f "$batch"' EXIT
cat > "$batch" <<JSON
[
  {"path": "agents.defaults.sandbox",
   "value": {"mode": "all", "backend": "openshell", "scope": "agent",
             "workspaceAccess": "rw"}},
  {"path": "plugins.entries.openshell.config",
   "value": {"mode": "remote", "from": "address-unknown-sandbox:0.1",
             "policy": "$repo/policies/$service.yaml", "providers": $providers,
             "autoProviders": false,
             "remoteWorkspaceDir": "/sandbox/workspace",
             "remoteAgentWorkspaceDir": "/sandbox/agent"}},
  {"path": "tools.sandbox.tools.allow",
   "value": ["exec", "process", "read", "ls", "write", "edit", "apply_patch"]},
  {"path": "tools.elevated.enabled", "value": false}
]
JSON
openclaw config set --batch-file "$batch" >/dev/null
openclaw config validate
openclaw sandbox explain --agent main 2>&1 \
  | grep -E '^ *(runtime|mode|backend|allow|deny|enabled|allowedByConfig)' | cut -c1-160
