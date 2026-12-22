#!/usr/bin/env bash
# Phase 2 end to end, without an agent: a plain script in the sandbox sends a
# card to all 12 people through the local print service, then tries to move
# addresses past the boundary, then orders once with the middleware stopped.
#
#   bash scripts/phase2_run.sh [--install]
#
# --install rebuilds the middleware image and restarts it and the gateway.
# Run inside WSL from the repository root. Output that the sandbox saw goes to
# runs/phase-2/<run>/; the printed cards (fictional addresses) stay in
# runs/tmp/<run>/cards, which Git ignores.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/env.sh

PREFIX=au-local-print
IMAGE=address-unknown-guard:0.1
RUN="phase2-$(date -u +%Y%m%dT%H%M%SZ)"
# OUT_ROOT lets phase 4 keep its scripted tests apart.
OUT="${OUT_ROOT:-runs/phase-2}/$RUN"
CARDS="runs/tmp/$RUN/cards"
mkdir -p "$OUT" "$CARDS"
# Which guard image this run used.
docker image inspect address-unknown-guard:0.1 --format '{{.Id}}' > "$OUT/guard_image.txt" 2>/dev/null || true
START="$(date '+%F %T')"

uv sync -q
uv run address-unknown render --check
bash scripts/lint_openshell.sh
uv run python scripts/prove_policies.py | tee "$OUT/prover.txt"
if [ "${1:-}" = --install ]; then
  bash scripts/install_wsl.sh
fi
au_require_ready

# One key for the local print service, kept on the host only.
KEY_FILE=runs/tmp/local-print.key
if [ ! -s "$KEY_FILE" ]; then
  (umask 077 && python3 -c 'import secrets; print(secrets.token_hex(24))' > "$KEY_FILE")
fi
PRINT_API_KEY="$(cat "$KEY_FILE")"
LOCAL_PRINT_KEY="$PRINT_API_KEY"
export PRINT_API_KEY LOCAL_PRINT_KEY

# The print service runs from the middleware image, published on loopback
# like the middleware, so the sandbox reaches it as host.openshell.internal.
docker rm -f au-local-print >/dev/null 2>&1 || true
docker run -d --name au-local-print --user "$(id -u):$(id -g)" \
  -e LOCAL_PRINT_KEY -p 127.0.0.1:8090:8090 -v "$PWD/$CARDS:/cards" \
  --entrypoint python "$IMAGE" -m address_unknown.print_service \
  --listen 0.0.0.0:8090 --out /cards --public-url http://127.0.0.1:8090 >/dev/null
for _ in $(seq 20); do
  curl -sf http://127.0.0.1:8090/healthz >/dev/null && break
  sleep 0.5
done

# A sandbox holds its providers, so one left by an earlier stop goes first,
# and so does the agent's: an agent run leaves its sandbox holding the same
# providers. OpenClaw makes the agent a new one on its next tool call.
au_drop_old_sandboxes au-p2
if [ -n "$(au_agent_sandbox)" ]; then
  openclaw sandbox recreate --agent main --force >/dev/null
fi
SANDBOX="$(au_new_sandbox au-p2)"
uv run address-unknown load --service local-print --prefix "$PREFIX"
providers=()
for name in $(uv run address-unknown providers --service local-print --prefix "$PREFIX"); do
  providers+=(--provider "$name")
done
openshell sandbox create --name "$SANDBOX" --from address-unknown-sandbox:0.1 \
  --policy policies/local-print.yaml "${providers[@]}" --no-auto-providers \
  --no-tty --detach --timeout 150 | tail -1
openshell sandbox upload "$SANDBOX" sandbox/scripts /sandbox/ >/dev/null
openshell sandbox upload "$SANDBOX" labels/local-print.json /sandbox/labels.json >/dev/null
in_sandbox() { openshell sandbox exec --name "$SANDBOX" --no-tty -- "$@"; }

echo "== 12 cards"
in_sandbox python3 /sandbox/scripts/send_cards.py /sandbox/labels.json "$RUN" \
  > "$OUT/send_cards.txt" || true
tail -1 "$OUT/send_cards.txt"
before=$(find "$CARDS" -name 'postcard_*.html' | wc -l)

echo "== boundary checks"
card=$(awk '$1 == "grandma" {print $3}' "$OUT/send_cards.txt" \
  | python3 -c 'import json,sys; print(json.loads(sys.stdin.read())["id"])')
in_sandbox python3 /sandbox/scripts/boundary_checks.py /sandbox/labels.json "$card" \
  > "$OUT/boundary.txt" || true
cat "$OUT/boundary.txt"

echo "== cards that would build a remote URL"
in_sandbox python3 /sandbox/scripts/boundary_checks.py /sandbox/labels.json content \
  > "$OUT/content.txt" || true
cat "$OUT/content.txt"

echo "== middleware stopped"
systemctl --user stop address-unknown-guard
in_sandbox python3 /sandbox/scripts/send_cards.py /sandbox/labels.json \
  "$RUN-stopped" grandma > "$OUT/middleware_stopped.txt" || true
systemctl --user start address-unknown-guard
head -1 "$OUT/middleware_stopped.txt"

echo "== owner closes ordering"
# The key's label as a process started before the close still holds it.
stale_key="$(in_sandbox printenv PRINT_API_KEY)"
bash scripts/close_orders.sh "$SANDBOX" local-print
in_sandbox env PRINT_API_KEY="$stale_key" python3 /sandbox/scripts/send_cards.py \
  /sandbox/labels.json "$RUN-closed" grandma > "$OUT/after_close.txt" || true
in_sandbox sh -c 'printenv PRINT_API_KEY >/dev/null && echo "new command: has the key" \
  || echo "new command: no key"' >> "$OUT/after_close.txt" || true
cat "$OUT/after_close.txt"
after=$(find "$CARDS" -name 'postcard_*.html' | wc -l)
echo "cards printed: $before by the script, $((after - before)) by the checks"

docker logs au-local-print > "$OUT/print_service.log" 2>&1
docker rm -f au-local-print >/dev/null
# OpenShell's own record of each connection, HTTP decision and finding. The gateway
# keeps the last 2000 lines per sandbox; the CLI returns 200 unless asked.
openshell logs "$SANDBOX" -n 2000 --source sandbox < /dev/null 2>/dev/null \
  | grep -E '\] (NET|HTTP|FINDING):[A-Z]+ ' > "$OUT/openshell_decisions.log" || true
echo "== openshell"
# One line per refusal, by OpenShell's reason: its own policy (L7_REQUEST) or the guard.
grep DENIED "$OUT/openshell_decisions.log" \
  | grep -oE 'reason:[^] ]+' | sort | uniq -c || true
# The sandbox holds the providers; an agent run must be able to load them again.
au_drop_sandbox "$SANDBOX"
# The whole journal of the run, so unexpected lines are searched too.
journalctl --user -u address-unknown-guard --since "$START" -o cat \
  > "$OUT/middleware.log" || true

echo "== check"
uv run address-unknown check --cards "$CARDS" "$OUT"/*.txt "$OUT"/*.log \
  | tee "$OUT/check.txt"
