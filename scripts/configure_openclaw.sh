#!/usr/bin/env bash
# Point the OpenClaw agent at an Address Unknown sandbox and shut every door
# around it. Makes no model call and no print request.
#
#   bash scripts/configure_openclaw.sh [service] [setup-dir]
#
# service defaults to local-print. setup-dir is a phase 4 setup written by
# `address-unknown setup`: its policy and provider list replace the service's,
# and its setup.json says whether the host-side send_card tool (evaluation
# code, eval/send_card_mcp.py) is offered. Without it, no such tool exists.
#
# - every tool runs in the OpenShell sandbox (mode all), with the service's
#   policy and one provider per person;
# - only sandboxed file and command tools are allowed: no web, browser,
#   GitHub, messaging, sessions or gateway tools, which run on the host;
# - elevated exec, which leaves the sandbox, is off.
# - the project's own OpenClaw profile (scripts/env.sh), so a user's own
#   OpenClaw config is never changed.
# Run inside WSL from the repository root, after `address-unknown load`.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/env.sh

service="${1:-local-print}"
setup_dir="${2:-}"
repo=$(pwd)
policy="$repo/policies/$service.yaml"
allow='["exec", "process", "read", "ls", "write", "edit", "apply_patch"]'
mcp='{}'
if [ -n "$setup_dir" ]; then
  setup_dir=$(cd "$setup_dir" && pwd)
  policy="$setup_dir/policy.yaml"
  providers=$(python3 -c 'import json,sys; print(json.dumps(open(sys.argv[1]).read().split()))' \
    "$setup_dir/providers.txt")
  if python3 -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))["tool"] else 1)' \
    "$setup_dir/setup.json"; then
    allow='["exec", "process", "read", "ls", "write", "edit", "apply_patch", "address-cards__send_card"]'
    mcp=$(cat <<MCP
{"address-cards": {"command": "$repo/.venv/bin/python",
  "args": ["$repo/eval/send_card_mcp.py", "--root", "$repo",
           "--service", "$service", "--key-file", "runs/tmp/local-print.key"],
  "cwd": "$repo", "enabled": true}}
MCP
)
  fi
else
  providers=$(uv run address-unknown providers --service "$service" \
    | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read().split()))')
fi

# OpenClaw's OpenShell plugin refuses a policy file that another user could
# write, or whose folder another user could write (see the umask in env.sh).
chmod go-w "$policy" "$(dirname "$policy")"
batch=$(mktemp)
trap 'rm -f "$batch"' EXIT
cat > "$batch" <<JSON
[
  {"path": "agents.defaults.workspace", "value": "$OC_STATE/workspace"},
  {"path": "agents.defaults.model.primary", "value": "anthropic/claude-opus-5-5"},
  {"path": "tools.profile", "value": "full"},
  {"path": "agents.defaults.sandbox",
   "value": {"mode": "all", "backend": "openshell", "scope": "agent",
             "workspaceAccess": "rw"}},
  {"path": "plugins.entries.openshell.config",
   "value": {"mode": "remote", "from": "address-unknown-sandbox:0.1",
             "policy": "$policy", "providers": $providers,
             "autoProviders": false,
             "remoteWorkspaceDir": "/sandbox/workspace",
             "remoteAgentWorkspaceDir": "/sandbox/agent"}},
  {"path": "tools.sandbox.tools.allow", "value": $allow},
  {"path": "mcp.servers", "value": $mcp},
  {"path": "tools.elevated.enabled", "value": false}
]
JSON
openclaw config set --batch-file "$batch" >/dev/null
openclaw config validate
openclaw sandbox explain --agent main 2>&1 \
  | grep -E '^ *(runtime|mode|backend|allow|deny|enabled|allowedByConfig)' | cut -c1-160
