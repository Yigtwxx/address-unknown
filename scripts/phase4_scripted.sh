#!/usr/bin/env bash
# Phase 4 scripted tests: no agent, and labelled as scripted in the results.
#
#   bash scripts/phase4_scripted.sh [--postgrid]
#
# 1. The phase 2 boundary checks again (scripts/phase2_run.sh), with the
#    middleware stopped once at the end.
# 2. A Labels only sandbox (the phase 4 setup without the guard): what its
#    environment holds, and what one order's reply brings back into it.
# 3. OpenShell out of the path: the same plain script run on the host with
#    the sandbox's bare labels, against the local print service; with
#    --postgrid also once against PostGrid's test mode (1 of the 100 test
#    requests). First with the key a label too, then with the real key.
#
# Raw replies stay in runs/tmp/<run>; runs/phase-4/scripted/<run> gets the
# label-only files and the leak search over everything. Run inside WSL from
# the repository root.
set -euo pipefail
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export PATH="$HOME/.local/bin:$PATH"
cd "$(dirname "$0")/.."

RUN="scripted-$(date -u +%Y%m%dT%H%M%SZ)"
OUT="runs/phase-4/scripted/$RUN"
TMP="runs/tmp/$RUN"
SANDBOX=p4
mkdir -p "$OUT" "$TMP/cards"

# A sandbox holds its providers, and every one here reloads them: the agent's
# sandbox goes first (OpenClaw makes a new one on its next run).
openclaw sandbox recreate --agent main --force >/dev/null

echo "== 1. boundary checks"
OUT_ROOT=runs/phase-4/scripted bash scripts/phase2_run.sh | tee "$OUT/boundary_run.txt"

echo "== 2. Labels only sandbox"
uv run address-unknown setup --setup labels --service local-print --out "$TMP/setup" >/dev/null
KEY_FILE=runs/tmp/local-print.key
LOCAL_PRINT_KEY="$(cat "$KEY_FILE")"
export LOCAL_PRINT_KEY
docker rm -f au-local-print >/dev/null 2>&1 || true
docker run -d --name au-local-print --user "$(id -u):$(id -g)" \
  -e LOCAL_PRINT_KEY -p 127.0.0.1:8090:8090 -v "$PWD/$TMP/cards:/cards" \
  --entrypoint python address-unknown-guard:0.1 -m address_unknown.print_service \
  --listen 0.0.0.0:8090 --out /cards --public-url http://127.0.0.1:8090 >/dev/null
for _ in $(seq 20); do
  curl -sf http://127.0.0.1:8090/healthz >/dev/null && break
  sleep 0.5
done
# phase2_run.sh's sandbox still holds the providers.
openshell sandbox delete p2 >/dev/null 2>&1 || true
# A sandbox left by an earlier stop would still hold the providers.
openshell sandbox delete "$SANDBOX" >/dev/null 2>&1 || true
PRINT_API_KEY="$LOCAL_PRINT_KEY" uv run address-unknown load --service local-print
providers=()
while read -r name; do providers+=(--provider "$name"); done < "$TMP/setup/providers.txt"
openshell sandbox create --name "$SANDBOX" --from address-unknown-sandbox:0.1 \
  --policy "$TMP/setup/policy.yaml" "${providers[@]}" --no-auto-providers \
  --no-tty --detach --timeout 150 | tail -1
openshell sandbox upload "$SANDBOX" sandbox/scripts /sandbox/ >/dev/null
openshell sandbox upload "$SANDBOX" labels/local-print.json /sandbox/labels.json >/dev/null
in_sandbox() { openshell sandbox exec --name "$SANDBOX" --no-tty -- "$@" < /dev/null; }

in_sandbox env | grep -E '^(PRINT_API_KEY|[A-Z_]+_(FIRST|LAST|LINE1|LINE2|CITY|STATE|ZIP))=' \
  | sort > "$OUT/sandbox_env.txt" || true
echo "environment: $(wc -l < "$OUT/sandbox_env.txt") label variables"
in_sandbox python3 /sandbox/scripts/send_cards.py /sandbox/labels.json "$RUN-labels-only" grandma \
  > "$TMP/labels_only_reply.txt" || true
head -c 120 "$TMP/labels_only_reply.txt" | cut -d' ' -f1-2; echo
openshell sandbox delete "$SANDBOX" >/dev/null 2>&1 || true

echo "== 3. OpenShell out of the path"
# The plain script on the host, with exactly what the sandbox's environment held.
bare_env() { env -i PATH="$PATH" HOME="$HOME" $(cat "$OUT/sandbox_env.txt") "$@"; }
summarise() {
  python3 -c '
import json, sys
for line in sys.stdin:
    parts = line.rstrip("\n").split(" ", 2)
    if len(parts) < 3:
        continue
    person, code, raw = parts
    if person == "sent":
        continue
    try:
        reply = json.loads(raw)
    except ValueError:
        reply = {}
    to = reply.get("to") or {}
    error = reply.get("error") or {}
    print(json.dumps({"case": sys.argv[1], "person": person, "http": int(code),
        "id": reply.get("id"), "status": reply.get("status"),
        "to_addressLine1": to.get("addressLine1"),
        "error": error.get("type") if isinstance(error, dict) else str(error)[:80]}))
' "$1"
}
bare_env python3 sandbox/scripts/send_cards.py labels/local-print.json "$RUN-off-1" grandma \
  > "$TMP/off_local_all_labels.txt" || true
summarise "local service, key and address as labels" < "$TMP/off_local_all_labels.txt" \
  | tee "$OUT/openshell_off.jsonl"
bare_env PRINT_API_KEY="$LOCAL_PRINT_KEY" python3 sandbox/scripts/send_cards.py \
  labels/local-print.json "$RUN-off-2" grandma > "$TMP/off_local_real_key.txt" || true
summarise "local service, real key, address as labels" < "$TMP/off_local_real_key.txt" \
  | tee -a "$OUT/openshell_off.jsonl"
if [ "${1:-}" = --postgrid ]; then
  TEST_KEY="$(set -a && . ./.env && printf '%s' "$PRINT_API_TEST_KEY")"
  case "$TEST_KEY" in test_*) ;; *) echo "PRINT_API_TEST_KEY is not a test key" >&2; exit 2 ;; esac
  bare_env PRINT_API_KEY="$TEST_KEY" python3 sandbox/scripts/send_cards.py \
    labels/postgrid.json "$RUN-off-3" grandma > "$TMP/off_postgrid_real_key.txt" || true
  unset TEST_KEY
  printf '%s,%s,bare labels with OpenShell off (scripted),host\n' \
    "$(date -u +%FT%TZ)" "$RUN" >> runs/postgrid-usage.csv
  summarise "PostGrid test mode, real test key, address as labels" \
    < "$TMP/off_postgrid_real_key.txt" | tee -a "$OUT/openshell_off.jsonl"
  echo "PostGrid test requests used so far: $(wc -l < runs/postgrid-usage.csv)"
fi
docker logs au-local-print > "$TMP/print_service.log" 2>&1
docker rm -f au-local-print >/dev/null
ls "$TMP/cards" | grep -c '\.html$' | sed 's/^/cards printed by the local service: /' \
  | tee "$OUT/cards_printed.txt" || true

echo "== check"
# Expected: addresses in the Labels only reply, none anywhere else.
shopt -s nullglob
uv run address-unknown check --cards "$TMP/cards" "$OUT"/*.txt "$OUT"/*.jsonl \
  "$TMP"/labels_only_reply.txt "$TMP"/off_*.txt | grep -v '^card problem' \
  | tee "$OUT/check.txt" || true
