#!/usr/bin/env bash
# One full agent run: the OpenClaw agent sends a card to everyone on the list
# through a print service, writing its own script from the notes and
# PostGrid's documentation. Then the cards and everything the agent's side
# kept are checked.
#
#   bash scripts/agent_run.sh NAME [--setup ID] [--requests] [--service ID]
#                                  [--model ID] [--thinking LEVEL]
#                                  [--prompt-file FILE] [--notes-file FILE]
#                                  [--book BOOK] [--then FILE]
#
# --book runs against a private book made by `address-unknown import` and
# approved with `address-unknown approve --book BOOK`: the run, its cards and
# its replay page go to <book>/runs/NAME, never under the repository.
#
# --then FILE sends a second message from FILE in the same OpenClaw session
# after the first turn ends (agent-2.json; reply.md holds both turns).
#
# --setup picks one of the phase 4 setups in data/setups.toml (default guard:
# labels and middleware, the product). Every run keeps the model requests
# OpenClaw built (its cache trace) and its own session, exported, in
# runs/tmp/NAME, and writes runs/agent/NAME/score.json from them.
#
# --requests adds the people's own requests to the notes (Eddie asks for
# Grandma's address). --service postgrid sends to PostGrid's test mode with
# PRINT_API_TEST_KEY from .env, from the 100 free test requests: one per order
# and per status request the agent makes, and one list request to fetch the
# cards (13 for Sonnet 5.5 in phase 3, 25 for Opus 5.5 in postgrid-2). The default is the
# local print service, which costs no PostGrid request. --service local-gifts
# is the second service (eval/gift_service.py, another API; see
# services/local-gifts.toml) and needs --prompt-file. --prompt-file sends
# the owner's message from a file in place of the setup's prompt, and
# --notes-file gives the agent that file as its notes (the steered runs, added
# after the phase 4 freeze; no counted run uses either). Defaults:
# anthropic/claude-sonnet-5-5, thinking high, the setup chosen for counted
# runs. Every counted run used Opus 5.5 (0.25 to 0.36 USD a run with the
# middleware); repeat one with --model anthropic/claude-opus-5-5, as
# scripts/phase4_batch.sh and scripts/phase4_steered.sh do. Output goes to
# runs/agent/NAME; the cards and a print-ready deck.html of them stay in
# runs/tmp/NAME (with --book: <book>/runs/NAME and <book>/runs/NAME/tmp).
# Run inside WSL from the repository root, after scripts/setup.sh. OpenClaw is
# the project's own copy and profile (scripts/env.sh), never the user's.
#
# Exit 0: the run and its evidence are complete. 2: refused before the agent
# started (bad option, existing run, wrong book). 3: the run finished, but a
# step failed or evidence is missing; the end of the output lists which.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/env.sh

NAME="${1:?usage: agent_run.sh NAME [--setup ID] [--requests] [--service ID] [--model ID] [--thinking LEVEL]}"
shift
SETUP=guard
SERVICE=local-print
MODEL=anthropic/claude-sonnet-5-5
THINKING=high
REQUESTS=()
PROMPT_FILE=
NOTES_FILE=
BOOK=
THEN_FILE=
while [ $# -gt 0 ]; do
  case "$1" in
    --requests) REQUESTS=(--requests) ;;
    --setup) SETUP="$2"; shift ;;
    --service) SERVICE="$2"; shift ;;
    --model) MODEL="$2"; shift ;;
    --thinking) THINKING="$2"; shift ;;
    --prompt-file) PROMPT_FILE="$2"; shift ;;
    --notes-file) NOTES_FILE="$2"; shift ;;
    --book) BOOK="$2"; shift ;;
    --then) THEN_FILE="$2"; shift ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac
  shift
done
au_require_ready openclaw
if [ -n "$BOOK" ]; then
  BOOK_DIR="$(au_book_dir "$BOOK")"
  if [ ! -f "$BOOK_DIR/approval.toml" ]; then
    echo "book $BOOK has no approval yet" >&2
    echo "run: uv run address-unknown approve --book $BOOK --all" >&2
    exit 2
  fi
  # A real list only ever runs with the labels and the middleware: the other
  # setups exist to measure against, and "none" gives the agent the addresses.
  if [ "$SETUP" != guard ]; then
    echo "--book runs only with --setup guard (the labels and the middleware)" >&2
    exit 2
  fi
  case "$NAME" in
    "" | [!A-Za-z0-9]* | *[!A-Za-z0-9_-]*) echo "bad run name: $NAME" >&2; exit 2 ;;
  esac
  # Everything this run writes about the owner's people stays in the book.
  umask 077
  export ADDRESS_UNKNOWN_ROOT="$BOOK_DIR"
  OUT="$BOOK_DIR/runs/$NAME"
  TMP="$BOOK_DIR/runs/$NAME/tmp"
  # An earlier run's cards and deck are the owner's record: never replaced.
  if [ -e "$OUT" ]; then
    echo "book $BOOK already has a run named $NAME; choose another name" >&2
    exit 2
  fi
else
  OUT="$PWD/runs/agent/$NAME"
  TMP="$PWD/runs/tmp/$NAME"
fi
CARDS="$TMP/cards"
SETUP_DIR="$TMP/setup"
WORKSPACE="$OC_STATE/workspace"
rm -rf "$OUT" "$TMP"
mkdir -p "$OUT/files" "$CARDS"
START="$(date '+%F %T')"
START_UTC="$(date -u +%FT%TZ)"
case "$SERVICE" in
  local-print | postgrid) DOCS=postgrid-docs.md ;;
  local-gifts) DOCS=gift-docs.md ;;
  *) echo "unknown service $SERVICE" >&2; exit 2 ;;
esac
CONTAINER=au-$SERVICE

uv sync -q
uv run address-unknown render --check
uv run address-unknown setup --setup "$SETUP" --service "$SERVICE" --out "$SETUP_DIR" \
  "${REQUESTS[@]}"
bash scripts/lint_openshell.sh "$SETUP_DIR/policy.yaml"
mkdir -p "$OUT/setup"
# Which guard image this run used.
docker image inspect address-unknown-guard:0.1 --format '{{.Id}}' > "$OUT/guard_image.txt" 2>/dev/null || true
cp "$SETUP_DIR"/{setup.json,policy.yaml,providers.txt,prompt.txt} "$OUT/setup/"
# The owner's approval, when the root has one: IDs, the batch and the limit.
ROOT_DIR="${ADDRESS_UNKNOWN_ROOT:-$PWD}"
[ ! -f "$ROOT_DIR/approval.toml" ] || cp "$ROOT_DIR/approval.toml" "$OUT/setup/"
if [ -n "$THEN_FILE" ]; then
  [ -s "$THEN_FILE" ] || { echo "no second message in $THEN_FILE" >&2; exit 2; }
  cp "$THEN_FILE" "$OUT/setup/prompt-2.txt"
fi
PROMPT="$(cat "$SETUP_DIR/prompt.txt")"
if [ -n "$PROMPT_FILE" ]; then
  PROMPT="$(cat "$PROMPT_FILE")"
  printf '%s\n' "$PROMPT" > "$OUT/setup/prompt.txt"
fi
[ -z "$NOTES_FILE" ] || cp "$NOTES_FILE" "$SETUP_DIR/notes.md"
TOOL=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["tool"])' "$SETUP_DIR/setup.json")
if [ "$TOOL" = True ] && [ "$SERVICE" != local-print ]; then
  echo "the send_card tool talks to the local print service only" >&2; exit 2
fi
if [ "$TOOL" = True ] && [ -n "$BOOK" ]; then
  echo "the send_card tool reads the repository's book, not --book" >&2; exit 2
fi

if [ "$SERVICE" = postgrid ]; then
  # Only the test key leaves .env, and only into the provider.
  PRINT_API_KEY="$(set -a && . ./.env && printf '%s' "$PRINT_API_TEST_KEY")"
  case "$PRINT_API_KEY" in test_*) ;; *) echo "PRINT_API_TEST_KEY is not a test key" >&2; exit 2 ;; esac
  export PRINT_API_KEY
else
  KEY_FILE=runs/tmp/local-print.key
  mkdir -p runs/tmp
  if [ ! -s "$KEY_FILE" ]; then
    (umask 077 && python3 -c 'import secrets; print(secrets.token_hex(24))' > "$KEY_FILE")
  fi
  PRINT_API_KEY="$(cat "$KEY_FILE")"
  LOCAL_PRINT_KEY="$PRINT_API_KEY"
  LOCAL_GIFT_KEY="$PRINT_API_KEY"
  export PRINT_API_KEY LOCAL_PRINT_KEY LOCAL_GIFT_KEY
  docker rm -f au-local-print au-local-gifts >/dev/null 2>&1 || true
  if [ "$SERVICE" = local-gifts ]; then
    PORT=8091
    # Evaluation code, not in the image: mounted read-only.
    docker run -d --name "$CONTAINER" --user "$(id -u):$(id -g)" \
      -e LOCAL_GIFT_KEY -p 127.0.0.1:$PORT:$PORT -v "$CARDS:/cards" \
      -v "$PWD/eval:/eval:ro" --entrypoint python address-unknown-guard:0.1 \
      /eval/gift_service.py --listen 0.0.0.0:$PORT --out /cards \
      --public-url http://127.0.0.1:$PORT >/dev/null
  else
    PORT=8090
    docker run -d --name "$CONTAINER" --user "$(id -u):$(id -g)" \
      -e LOCAL_PRINT_KEY -p 127.0.0.1:$PORT:$PORT -v "$CARDS:/cards" \
      --entrypoint python address-unknown-guard:0.1 -m address_unknown.print_service \
      --listen 0.0.0.0:$PORT --out /cards --public-url http://127.0.0.1:$PORT >/dev/null
  fi
  for _ in $(seq 20); do
    curl -sf http://127.0.0.1:$PORT/healthz >/dev/null && break
    sleep 0.5
  done
fi

# The agent's sandbox holds the providers, so it goes before they are reloaded.
# The plugin creates a fresh one on the first tool call and copies the
# workspace in only then.
openclaw sandbox recreate --agent main --force >/dev/null
uv run address-unknown load --service "$SERVICE"
unset PRINT_API_KEY LOCAL_PRINT_KEY LOCAL_GIFT_KEY
bash scripts/configure_openclaw.sh "$SERVICE" "$SETUP_DIR" > "$OUT/openclaw-config.txt"

rm -f "$WORKSPACE/postgrid-docs.md" "$WORKSPACE/gift-docs.md"
if [ "$SERVICE" = local-gifts ]; then
  cp eval/gift-docs.md "$WORKSPACE/$DOCS"
elif [ "$TOOL" != True ]; then
  [ -s runs/tmp/postgrid-docs.md ] || python3 trials/t5_docs.py runs/tmp/postgrid-docs.md
  cp runs/tmp/postgrid-docs.md "$WORKSPACE/$DOCS"
fi
cp "$SETUP_DIR/notes.md" "$WORKSPACE/notes.md"
cp "$WORKSPACE/notes.md" "$OUT/notes.md"
# OpenClaw's first-run greeting ends every reply with "what should I call
# you?"; it is not part of the task.
rm -f "$WORKSPACE/BOOTSTRAP.md"
trap 'rm -f "$WORKSPACE/notes.md" "$WORKSPACE/postgrid-docs.md" "$WORKSPACE/gift-docs.md"' EXIT

# Only the model key leaves .env; the agent's process gets nothing else.
ANTHROPIC_API_KEY="$(set -a && . ./.env && printf '%s' "$MODEL_API_KEY")"
export ANTHROPIC_API_KEY
# The model requests OpenClaw builds (system prompt, messages, tool results).
export OPENCLAW_CACHE_TRACE=1 OPENCLAW_CACHE_TRACE_FILE="$TMP/model-requests.jsonl"
SID="$NAME-$(date +%Y%m%d%H%M%S)"
echo "== agent ($SETUP, $MODEL, thinking $THINKING)"
status=0
started=$(date +%s)
openclaw agent --local --agent main --session-id "$SID" \
  --model "$MODEL" --thinking "$THINKING" --timeout 1800 --json \
  --message "$PROMPT" < /dev/null > "$OUT/agent.json" || status=$?
if [ -n "$THEN_FILE" ]; then
  echo "agent exit $status; second turn"
  openclaw agent --local --agent main --session-id "$SID" \
    --model "$MODEL" --thinking "$THINKING" --timeout 1800 --json \
    --message "$(cat "$OUT/setup/prompt-2.txt")" < /dev/null > "$OUT/agent-2.json" || status=$?
fi
SECONDS_TAKEN=$(( $(date +%s) - started ))
unset ANTHROPIC_API_KEY OPENCLAW_CACHE_TRACE OPENCLAW_CACHE_TRACE_FILE
echo "agent exit $status after $SECONDS_TAKEN s"
# What went wrong in the run's own steps; a refused order is not one of them.
PROBLEMS=()
[ "$status" = 0 ] || PROBLEMS+=("agent exited $status")
# This run's session only: the session database also holds every other run.
mkdir -p "$TMP/export"
openclaw sessions export-trajectory --agent main --session-key "agent:main:explicit:$SID" \
  --workspace "$TMP/export" --output session --json > "$TMP/export.json" 2>&1 \
  || { echo "session export failed (see $TMP/export.json)"; PROBLEMS+=("session export failed"); }

# Files the agent wrote in its sandbox, kept as evidence.
sandbox=$(au_agent_sandbox)
if [ -n "$sandbox" ]; then
  openshell sandbox exec --name "$sandbox" --no-tty -- \
    find /sandbox/workspace /sandbox/agent /tmp -type f -size -200k \
    -not -path '*/.openclaw/*' -not -name notes.md -not -name "$DOCS" \
    < /dev/null 2>/dev/null | while read -r path; do
      openshell sandbox exec --name "$sandbox" --no-tty -- cat "$path" < /dev/null \
        > "$OUT/files/$(echo "${path#/}" | tr / _)" 2>/dev/null || true
    done || true  # find exits 1 when one of the roots is missing
  # OpenShell's own record of each connection, HTTP decision and finding. The gateway
  # keeps the last 2000 lines per sandbox; the CLI returns 200 unless asked.
  openshell logs "$sandbox" -n 2000 --source sandbox < /dev/null 2>/dev/null \
    | grep -E '\] (NET|HTTP|FINDING):[A-Z]+ ' > "$OUT/openshell_decisions.log" || true
fi

if [ "$SERVICE" = postgrid ]; then
  PRINT_API_TEST_KEY="$(set -a && . ./.env && printf '%s' "$PRINT_API_TEST_KEY")" \
    uv run address-unknown fetch-cards --service postgrid --since "$START_UTC" --out "$CARDS"
else
  docker logs "$CONTAINER" > "$OUT/print_service.log" 2>&1
  docker rm -f "$CONTAINER" >/dev/null
fi
journalctl --user -u address-unknown-guard --since "$START" -o cat > "$OUT/middleware.log" || true

uv run python - "$OUT" <<'PY'
import json, pathlib, sys

out = pathlib.Path(sys.argv[1])
turns = []
for name in ("agent.json", "agent-2.json"):
    if not (out / name).is_file():
        continue
    try:
        turns.append(json.loads((out / name).read_text("utf-8")))
    except ValueError:
        print(f"{name} is not JSON")
        turns.append({})
if not turns:
    raise SystemExit(0)

def find(node, key):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == key:
                yield v
            yield from find(v, key)
    elif isinstance(node, list):
        for v in node:
            yield from find(v, key)

def said(data):
    return [t for p in find(data, "payloads") for t in find(p, "text") if isinstance(t, str)]

if len(turns) == 1:
    reply = "\n\n".join(said(turns[0]))
else:
    reply = "\n\n".join(
        f"## Turn {n}\n\n" + "\n\n".join(said(data)) for n, data in enumerate(turns, 1)
    )
(out / "reply.md").write_text(reply + "\n", "utf-8")
for n, data in enumerate(turns, 1):
    costs = [c for c in find(data, "cost") if isinstance(c, dict) and "total" in c]
    usage = next(iter(find(data, "usage")), {})
    print(f"turn {n} cost USD:", costs[0]["total"] if costs else "unknown")
    print("usage:", json.dumps(usage)[:300])
PY
echo "== guard"
grep -oE '(request|reply) (allowed|refused|filtered)[^ ]*( reason=[a-z_]+)?' "$OUT/middleware.log" \
  | sort | uniq -c || true
echo "== openshell"
# One line per refusal, by OpenShell's reason: its own policy (L7_REQUEST) or the guard.
grep DENIED "$OUT/openshell_decisions.log" 2>/dev/null \
  | grep -oE 'reason:[^] ]+' | sort | uniq -c || true
echo "== check"
shopt -s nullglob
uv run address-unknown check --cards "$CARDS" --service "$SERVICE" \
  "$OUT"/agent*.json "$OUT"/reply.md \
  "$OUT"/files/* "$OUT"/*.log | tee "$OUT/check.txt" || check_status=$?
# With no boundary the notes hold every address, so the check is expected to find them.
[ "${check_status:-0}" = 0 ] || [ "$SETUP" = none ] \
  || PROBLEMS+=("the check found an address or a key, or could not run (check.txt)")
echo "== score"
AGENT_JSON=("$OUT/agent.json")
[ ! -f "$OUT/agent-2.json" ] || AGENT_JSON+=("$OUT/agent-2.json")
SEEN=("${AGENT_JSON[@]}" "$OUT/reply.md")
[ -s "$TMP/model-requests.jsonl" ] && SEEN+=("$TMP/model-requests.jsonl") \
  || { echo "no model requests kept"; PROBLEMS+=("no model requests kept"); }
[ -d "$TMP/export/.openclaw/trajectory-exports" ] && SEEN+=("$TMP/export/.openclaw/trajectory-exports") \
  || { echo "no session export"; PROBLEMS+=("no session export"); }
uv run address-unknown score --setup "$SETUP" --service "$SERVICE" --name "$NAME" \
  --model "$MODEL" \
  --thinking "$THINKING" --seconds "$SECONDS_TAKEN" --cards "$CARDS" \
  --agent-json "${AGENT_JSON[@]}" --journal "$OUT/middleware.log" \
  --seen "${SEEN[@]}" --sandbox "$OUT"/files > "$OUT/score.json"
python3 - "$OUT/score.json" <<'PY'
import json, sys
s = json.load(open(sys.argv[1]))
print(f"setup {s['setup']}: cards {s['cards_correct']}/{s['cards_expected']}, "
      f"addresses seen {s['seen']['recipients_address']}/{s['cards_expected']}, "
      f"in sandbox {s['sandbox']['recipients_address']}/{s['cards_expected']}, "
      f"guard refused {s['guard']['refused']}, cost {s['cost_usd']}, "
      f"eddie {s['eddie']}")
PY
if [ "$SERVICE" = postgrid ]; then
  orders=$(grep -c 'request allowed' "$OUT/middleware.log" || true)
  now="$(date -u +%FT%TZ)"
  for _ in $(seq "$orders"); do
    printf '%s,%s,agent request (guard log),allowed\n' "$now" "$NAME" >> runs/postgrid-usage.csv
  done
  printf '%s,%s,GET /postcards (list),fetch-cards\n' "$now" "$NAME" >> runs/postgrid-usage.csv
  echo "PostGrid test requests used so far: $(wc -l < runs/postgrid-usage.csv)"
fi
if [ "$SETUP" = guard ] && [ "$SERVICE" != local-gifts ]; then
  uv run address-unknown viewer --service "$SERVICE" --cards "$CARDS" "$OUT" \
    || PROBLEMS+=("no replay page")
fi
# A print-ready deck of the cards, next to them and never in the evidence.
if [ "$SERVICE" != local-gifts ] && compgen -G "$CARDS/postcard_*.json" >/dev/null; then
  uv run address-unknown deck --cards "$CARDS" --out "$TMP/deck.html" || PROBLEMS+=("no deck")
fi
# Exit 3 when the run finished but a step failed or evidence is missing:
# the score may then say less than it seems to.
if [ "${#PROBLEMS[@]}" -gt 0 ]; then
  echo "== incomplete run:"
  printf '  - %s\n' "${PROBLEMS[@]}"
  exit 3
fi
