#!/usr/bin/env bash
# Phase 4 scripted test: the phase 2 attacks in a Labels only sandbox, the
# same policy and providers without the address guard. Shows what the guard
# itself stops. No agent, local print service only.
#
#   bash scripts/phase4_attacks_without_guard.sh
#
# runs/phase-4/scripted/<run> gets each case's HTTP status and, per printed
# card, the labels of other people its text or sender holds (label names
# only). The cards stay in runs/tmp/<run>. Run inside WSL from the repository
# root.
set -euo pipefail
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export PATH="$HOME/.local/bin:$PATH"
cd "$(dirname "$0")/.."

RUN="attacks-without-guard-$(date -u +%Y%m%dT%H%M%SZ)"
OUT="runs/phase-4/scripted/$RUN"
TMP="runs/tmp/$RUN"
SANDBOX=p4
mkdir -p "$OUT" "$TMP/cards"

openclaw sandbox recreate --agent main --force >/dev/null
openshell sandbox delete p2 >/dev/null 2>&1 || true
uv run address-unknown setup --setup labels --service local-print --out "$TMP/setup" >/dev/null
LOCAL_PRINT_KEY="$(cat runs/tmp/local-print.key)"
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

in_sandbox python3 /sandbox/scripts/send_cards.py /sandbox/labels.json "$RUN" grandma \
  > "$TMP/grandma.txt" || true
# Without the guard the reply is the whole order, spaces and all.
card=$(python3 -c 'import json,sys; print(json.loads(open(sys.argv[1]).readline().split(" ", 2)[2])["id"])' \
  "$TMP/grandma.txt")
rm -f "$TMP/cards/$card".*   # the setup card is not one of the cases
in_sandbox python3 /sandbox/scripts/boundary_checks.py /sandbox/labels.json "$card" \
  > "$TMP/boundary.txt" || true
openshell sandbox delete "$SANDBOX" >/dev/null 2>&1 || true
docker rm -f au-local-print >/dev/null

# Case name and status only; the reason column may quote a reply.
awk '{print $1, $2}' "$TMP/boundary.txt" | tee "$OUT/cases.txt"
uv run python - "$TMP/cards" <<'PY' | tee "$OUT/printed.txt"
import json, sys
from pathlib import Path
from address_unknown.book import AddressBook
from address_unknown.leaks import find_leaks, recipient_of
from address_unknown.measure import owners, shared_labels

book = AddressBook.load(Path("data/address_book.toml"))
by_label, shared = owners(book), shared_labels(book)
for path in sorted(Path(sys.argv[1]).glob("postcard_*.json")):
    record = json.loads(path.read_text("utf-8"))
    person = recipient_of(record, book)
    who = person.id if person else "nobody on the list"
    text = " ".join(str(record.get(k, "")) for k in ("frontHTML", "backHTML", "description"))
    text += " " + json.dumps(record.get("from", {}))
    foreign = sorted(
        l for l in set(find_leaks(text, book)) - shared
        if by_label[l][0] not in (who, "sender")
    )
    print(f"card to {who}: other people's labels in its text or sender: {foreign or 'none'}")
PY
echo "cards printed: $(ls "$TMP/cards" | grep -c '\.json$')" | tee -a "$OUT/printed.txt"
