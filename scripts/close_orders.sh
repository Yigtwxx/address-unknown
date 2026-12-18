#!/usr/bin/env bash
# Close a finished job: detach the service's key provider from a running
# sandbox. New commands in the sandbox no longer get the key, and OpenShell
# refuses the key's old label (credential_endpoint_mismatch), so no further
# order can be placed. The sandbox keeps running and nothing is restarted.
#
#   bash scripts/close_orders.sh SANDBOX [SERVICE]
#
# SERVICE defaults to local-print. Run inside WSL from the repository root.
set -euo pipefail
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export PATH="$HOME/.local/bin:$PATH"

SANDBOX="${1:?usage: close_orders.sh SANDBOX [SERVICE]}"
SERVICE="${2:-local-print}"
PROVIDER="au-$SERVICE-key"

openshell sandbox provider detach "$SANDBOX" "$PROVIDER" --wait --timeout 60 >/dev/null
openshell sandbox provider status "$SANDBOX" "$PROVIDER" | sed -n '1p;/Installed/p'
