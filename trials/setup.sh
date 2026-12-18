#!/usr/bin/env bash
# Phase 1 setup: import the PostGrid profile, create the provider, start sandbox t1.
# Makes no request to PostGrid. Run from the repository root inside WSL.
set -euo pipefail
export XDG_RUNTIME_DIR="/run/user/$(id -u)"

set -a
. ./.env
. ./trials/people.env
set +a
export PRINT_API_KEY="$PRINT_API_TEST_KEY"

PROFILE=openshell/profiles/postgrid-test.yaml
openshell profile lint -f "$PROFILE"
if openshell profile describe postgrid-test --global >/dev/null 2>&1; then
  openshell profile update -f "$PROFILE" --global
else
  openshell profile import -f "$PROFILE" --global
fi

openshell sandbox delete t1 >/dev/null 2>&1 || true
openshell provider delete pg-trial >/dev/null 2>&1 || true
args=()
for key in PRINT_API_KEY $(grep -o '^AU_[A-Z0-9_]*' trials/people.env); do
  args+=(--credential "$key")
done
openshell provider create --name pg-trial --type postgrid-test "${args[@]}" >/dev/null
echo "provider pg-trial created with ${#args[@]} credential flags"

docker build -q -t address-unknown-sandbox:0.1 sandbox >/dev/null
openshell sandbox create --name t1 --from address-unknown-sandbox:0.1 \
  --policy policies/trial.yaml --provider pg-trial --no-auto-providers \
  --no-tty --detach --timeout 150 | tail -1
