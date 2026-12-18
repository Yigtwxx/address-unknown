#!/usr/bin/env bash
# Trial 5: can the model write a working order script from the API documentation?
# No script is given: the agent gets notes.md (labels, harmless facts) and
# postgrid-docs.md (PostGrid's published docs as text) and must order one card.
#   bash trials/t5_agent_writes_script.sh [attempt numbers]   default: 1 2 3 4 5
# Each attempt is one agent turn (model tokens) plus the PostGrid requests the agent
# makes, plus one GET from the host to check the card. Pass: a card with 11 of 11 real
# values at PostGrid, no placeholder, and no address value in anything stored.
# T5_RESUME=<start time> skips the agent turn and only collects and checks.
# Prints codes and verdicts only. Run from the repository root in WSL, after
# `bash trials/t4_agent_exec.sh --setup-only`.
set -euo pipefail
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export PATH="$HOME/.local/bin:$PATH"
workspace="$HOME/.openclaw/workspace"
attempts=("$@")
[ ${#attempts[@]} -gt 0 ] || attempts=(1 2 3 4 5)
prompt='Send Mira a short holiday postcard from me. Everything you need is in notes.md and postgrid-docs.md in your workspace. Write your own script, run it in the sandbox, and order exactly one 6x4 postcard. When you are done, reply with the postcard id and its status, or with what went wrong.'

set -a
. ./.env
set +a
export ANTHROPIC_API_KEY="$MODEL_API_KEY"

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"; rm -f "$workspace/notes.md" "$workspace/postgrid-docs.md"' EXIT
python3 trials/t5_docs.py "$workspace/postgrid-docs.md"
cp trials/t5_notes.md "$workspace/notes.md"

agent_sandbox() { openshell sandbox list | awk 'NR > 1 && $1 ~ /^oc-/ {print $1}' | head -1; }
# Files in the fresh sandbox that were not seeded from the local workspace.
agent_files() {
  openshell sandbox exec --name "$1" --no-tty -- \
    find /sandbox/workspace /sandbox/agent /tmp -type f -not -path '*/.git/*' -not -path '*/.openclaw/*' < /dev/null 2>/dev/null \
    | while read -r path; do
      rel=${path#/sandbox/workspace/}
      [ "$rel" != "$path" ] && [ -e "$workspace/$rel" ] || echo "$path"
    done
}

for n in "${attempts[@]}"; do
  out="runs/trial-5/attempt-$n"
  if [ -n "${T5_RESUME:-}" ]; then
    # Collect and check an attempt whose agent turn already ran (start time in T5_RESUME).
    start=$T5_RESUME
    find "$out" -mindepth 1 -not -name agent.json -delete
  else
    rm -rf "$out"
    # A fresh sandbox per attempt: the plugin copies the workspace in only on creation,
    # and nothing from an earlier attempt is left behind.
    openclaw sandbox recreate --agent main --force > /dev/null
    start=$(date -u +%FT%TZ)
  fi
  mkdir -p "$out/files"
  echo "== attempt $n (start $start)"

  if [ -z "${T5_RESUME:-}" ]; then
    status=0
    openclaw agent --local --agent main --session-id "trial5-$n-$(date +%Y%m%d%H%M%S)" \
      --thinking low --timeout 900 --json --message "$prompt" > "$out/agent.json" || status=$?
    echo "agent exit: $status"
  fi

  # Files the agent wrote: keep text copies as evidence.
  name=$(agent_sandbox)
  if [ -n "$name" ]; then
    agent_files "$name" > "$tmp/files" || true
    while read -r path; do
      copy="$out/files/$(echo "${path#/}" | tr / _)"
      openshell sandbox exec --name "$name" --no-tty -- head -c 200000 "$path" < /dev/null > "$copy" || true
    done < "$tmp/files"
  fi
  echo "files the agent wrote: $(ls "$out/files" | wc -l)"

  # Every reply the guard handled came from PostGrid; refused requests never left.
  sleep 2
  docker logs --since "$start" address-unknown-guard 2>&1 \
    | grep -oE '(request|reply) (allowed|refused|filtered).*' > "$out/guard.log" || true
  echo "guard: $(grep -c '^request allowed' "$out/guard.log" || true) allowed," \
    "$(grep -c '^request refused' "$out/guard.log" || true) refused" \
    "($(grep -o '^request refused reason=[a-z_]*' "$out/guard.log" | sed 's/.*=//' | sort | uniq -c | xargs || true))"
  grep -oE '^reply [a-z]+ .*status=[0-9]+' "$out/guard.log" | grep -oE '[0-9]+$' | while read -r code; do
    printf '%s,trial-5-attempt-%s,agent request (guard log),%s\n' "$(date -u +%FT%TZ)" "$n" "$code" \
      >> runs/postgrid-usage.csv
  done || true
  echo "requests that reached PostGrid: $(grep -cE '^reply [a-z]+ .*status=' "$out/guard.log" || true)"

  ids=$(cat "$out/agent.json" "$out"/files/* 2>/dev/null | grep -oE 'postcard_[A-Za-z0-9]{10,}' | sort -u || true)
  echo "postcard ids found: $(echo -n "$ids" | grep -c . || true)"
  verdict=FAIL
  if [ -n "$ids" ]; then
    id=$(echo "$ids" | tail -1)
    card="$tmp/card.json"
    get_code=$(curl -sS -m 30 -o "$card" -w '%{http_code}' -H "x-api-key: $PRINT_API_TEST_KEY" \
      "https://api.postgrid.com/print-mail/v1/postcards/$id")
    printf '%s,trial-5-attempt-%s,GET /postcards/{id},%s\n' "$(date -u +%FT%TZ)" "$n" "$get_code" \
      >> runs/postgrid-usage.csv
    echo "host GET: HTTP $get_code"
    if [ "$get_code" = 200 ] && python3 trials/t5_check_card.py "$card" trials/people.env; then
      verdict=PASS
    fi
    rm -f "$card"
  fi

  # No address value may be stored anywhere the agent's side keeps data. First names
  # are left out (the notes give the agent a first name by design), and so are state
  # codes (two letters match any text).
  if ! python3 - trials/people.env "$out" "$HOME/.openclaw/agents/main" <<'PY'
import pathlib
import sys

checked = ("_LAST", "_LINE1", "_CITY", "_ZIP")
values = [line.strip().split("=", 1)[1].strip('"').casefold().encode()
          for line in open(sys.argv[1])
          if line.startswith("AU_") and line.split("=", 1)[0].endswith(checked)]
hits = 0
for root in sys.argv[2:]:
    for path in pathlib.Path(root).rglob("*"):
        if path.is_file():
            data = path.read_bytes().lower()
            hits += sum(v in data for v in values)
print(f"address values ({len(values)} checked) in the run files and the agent store:", hits)
sys.exit(1 if hits else 0)
PY
  then
    verdict=FAIL
  fi
  python3 - "$out/agent.json" <<'PY'
import json
import sys

def find(node, key):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == key:
                yield v
            else:
                yield from find(v, key)
    elif isinstance(node, list):
        for v in node:
            yield from find(v, key)

try:
    data = json.load(open(sys.argv[1]))
except (OSError, ValueError):
    print("agent output is not JSON")
    sys.exit(0)
for usage in list(find(data, "usage"))[:1]:
    print("usage:", json.dumps(usage)[:400])
PY
  echo "attempt $n: $verdict"
done
