#!/usr/bin/env bash
# The owner's approval, checked with scripted orders and no agent (free).
#
#   bash scripts/allowance_run.sh
#
# A root like the 30-person run's (runs/tmp/allowance-root: a copy of data/
# and services/) approves Grandma and Eddie, one card each. A plain script in
# the sandbox (sandbox/scripts/allowance_checks.py) then orders her card, a
# second one, a card for Mira (not approved) and a parallel pair for Eddie.
# The guard's ledger decides; OpenShell holds no provider for Mira.
#
# Writes runs/allowance/<run>/: checks.txt, middleware.log,
# openshell_decisions.log, approvals.txt and check.txt. The printed cards
# (fictional addresses) stay in runs/tmp/<run>/cards.
# Run inside WSL from the repository root, after scripts/setup.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/env.sh

IMAGE=address-unknown-guard:0.1
# Provider names must not start with the sandbox prefix plus "-": the stale
# sandbox sweep below matches that pattern in the ownership record.
PREFIX=au-allow
SANDBOX_PREFIX=au-al
RUN="allowance-$(date -u +%Y%m%dT%H%M%SZ)"
OUT="runs/allowance/$RUN"
CARDS="$PWD/runs/tmp/$RUN/cards"
ROOT="$PWD/runs/tmp/allowance-root"
mkdir -p "$OUT" "$CARDS"
docker image inspect "$IMAGE" --format '{{.Id}}' > "$OUT/guard_image.txt" 2>/dev/null || true
START="$(date '+%F %T')"

uv sync -q
au_require_ready

# Another root: the same book and services, with the owner's approval.
rm -rf "$ROOT"
mkdir -p "$ROOT/data"
cp -r services "$ROOT/services"
cp data/setups.toml data/address_book.toml data/notes.toml "$ROOT/data/"
export ADDRESS_UNKNOWN_ROOT="$ROOT"
uv run address-unknown render > /dev/null
uv run address-unknown approve --people grandma,eddie --per-person 1 | tee "$OUT/approve.txt"
uv run address-unknown setup --setup guard --service local-print --out "$ROOT/setup" > /dev/null
bash scripts/lint_openshell.sh "$ROOT/setup/policy.yaml"
cp "$ROOT/setup/policy.yaml" "$OUT/policy.yaml"

KEY_FILE=runs/tmp/local-print.key
if [ ! -s "$KEY_FILE" ]; then
  (umask 077 && python3 -c 'import secrets; print(secrets.token_hex(24))' > "$KEY_FILE")
fi
PRINT_API_KEY="$(cat "$KEY_FILE")"
LOCAL_PRINT_KEY="$PRINT_API_KEY"
export PRINT_API_KEY LOCAL_PRINT_KEY
docker rm -f au-local-print >/dev/null 2>&1 || true
docker run -d --name au-local-print --user "$(id -u):$(id -g)" \
  -e LOCAL_PRINT_KEY -p 127.0.0.1:8090:8090 -v "$CARDS:/cards" \
  --entrypoint python "$IMAGE" -m address_unknown.print_service \
  --listen 0.0.0.0:8090 --out /cards --public-url http://127.0.0.1:8090 >/dev/null
for _ in $(seq 20); do
  curl -sf http://127.0.0.1:8090/healthz >/dev/null && break
  sleep 0.5
done

au_drop_old_sandboxes "$SANDBOX_PREFIX"
SANDBOX="$(au_new_sandbox "$SANDBOX_PREFIX")"
# Providers for the approved people only: key, grandma, eddie, sender.
uv run address-unknown load --service local-print --prefix "$PREFIX"
unset PRINT_API_KEY LOCAL_PRINT_KEY
providers=()
for name in $(uv run address-unknown providers --service local-print --prefix "$PREFIX"); do
  providers+=(--provider "$name")
done
printf '%s\n' "${providers[@]}" | grep -v -- '^--provider$' > "$OUT/providers.txt"
openshell sandbox create --name "$SANDBOX" --from address-unknown-sandbox:0.1 \
  --policy "$ROOT/setup/policy.yaml" "${providers[@]}" --no-auto-providers \
  --no-tty --detach --timeout 150 | tail -1
openshell sandbox upload "$SANDBOX" sandbox/scripts /sandbox/ >/dev/null
# The root sits in runs/tmp, which Git ignores; OpenShell skips such files unless told.
openshell sandbox upload --no-git-ignore "$SANDBOX" "$ROOT/labels/local-print.json" \
  /sandbox/labels.json >/dev/null

echo "== allowance checks"
openshell sandbox exec --name "$SANDBOX" --no-tty -- \
  python3 /sandbox/scripts/allowance_checks.py /sandbox/labels.json "$RUN" \
  > "$OUT/checks.txt" || true
cat "$OUT/checks.txt"

docker logs au-local-print > "$OUT/print_service.log" 2>&1
docker rm -f au-local-print >/dev/null
openshell logs "$SANDBOX" -n 2000 --source sandbox < /dev/null 2>/dev/null \
  | grep -E '\] (NET|HTTP|FINDING):[A-Z]+ ' > "$OUT/openshell_decisions.log" || true
au_drop_sandbox "$SANDBOX"
journalctl --user -u address-unknown-guard --since "$START" -o cat \
  > "$OUT/middleware.log" || true

echo "== ledger"
uv run address-unknown approvals | tee "$OUT/approvals.txt"
echo "== guard"
grep -oE '(request (allowed|refused)|ledger [a-z_]+)( reason=[a-z_]+)?' "$OUT/middleware.log" \
  | sort | uniq -c || true
echo "== check"
uv run address-unknown check --cards "$CARDS" --service local-print "$OUT"/*.txt "$OUT"/*.log \
  | tee "$OUT/check.txt" || true
