# Shared settings for the scripts. Source it after `cd` to the repository root:
#
#   . scripts/env.sh
#
# Pinned versions, where this project's private tools live, and an `openclaw`
# that always runs the pinned copy with this project's own profile, so a
# user's own OpenClaw config, agents, sandboxes and MCP servers are never read
# or changed. scripts/setup.sh installs everything named here.

AU_OPENSHELL_VERSION=0.1.12
AU_OPENCLAW_VERSION=2026.12.14
AU_NODE_VERSION=24.22.1
AU_UV_VERSION=0.11.29

# The private tools: Node, OpenClaw and, when the system has none, uv.
AU_HOME="${AU_HOME:-$HOME/.local/share/address-unknown}"
# OpenClaw keeps this profile's config, workspace and sessions here.
AU_PROFILE=address-unknown
OC_STATE="$HOME/.openclaw-$AU_PROFILE"

export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
export PATH="$AU_HOME/bin:$HOME/.local/bin:$PATH"

# Never whatever `openclaw` is on PATH: that may be the user's own.
openclaw() {
  if [ ! -x "$AU_HOME/bin/openclaw" ]; then
    echo "this project's OpenClaw is not installed; run: bash scripts/setup.sh" >&2
    return 127
  fi
  "$AU_HOME/bin/openclaw" "$@"
}

# Name of the OpenShell sandbox OpenClaw made for this profile's agent, empty
# when there is none. A user's own OpenClaw sandboxes are never picked.
au_agent_sandbox() {
  openclaw sandbox list --json 2>/dev/null | python3 -c '
import json, sys
try:
    rows = json.load(sys.stdin).get("containers", [])
except ValueError:
    rows = []
names = [r["containerName"] for r in rows if r.get("backendId") == "openshell"]
print(names[0] if names else "")'
}

# Stops with a pointer to setup.sh when what a run needs is not up, for
# example after WSL restarted and rewrote /etc/hosts. Pass "openclaw" when
# the run needs the agent too.
au_require_ready() {
  local missing=()
  getent hosts host.openshell.internal | grep -q '^127\.0\.0\.1' \
    || missing+=("the /etc/hosts line for host.openshell.internal")
  systemctl --user is-active --quiet address-unknown-guard || missing+=("the middleware service")
  systemctl --user is-active --quiet openshell-gateway || missing+=("the OpenShell gateway")
  if [ "${1:-}" = openclaw ] && [ ! -x "$AU_HOME/bin/openclaw" ]; then
    missing+=("this project's OpenClaw")
  fi
  if [ "${#missing[@]}" -gt 0 ]; then
    printf 'not ready: %s\n' "${missing[@]}" >&2
    echo "run: bash scripts/setup.sh" >&2
    exit 1
  fi
}
