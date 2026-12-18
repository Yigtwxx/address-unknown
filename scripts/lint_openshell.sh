#!/usr/bin/env bash
# Validate every sandbox policy and provider profile with OpenShell's own
# offline lint, so a run never starts from a file OpenShell would reject.
#
#   bash scripts/lint_openshell.sh [extra-policy.yaml ...]
#
# Run inside WSL from the repository root. Files come from
# ADDRESS_UNKNOWN_ROOT when it is set, as in the 30-person run. Stops at the
# first invalid file, with OpenShell's own message.
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
ROOT="${ADDRESS_UNKNOWN_ROOT:-$PWD}"

count=0
for policy in "$ROOT"/policies/*.yaml "$@"; do
  openshell policy lint "$policy" >/dev/null
  count=$((count + 1))
done
openshell profile lint --from "$ROOT/openshell/profiles" >/dev/null
echo "openshell lint: $count policies and the provider profiles are valid"
