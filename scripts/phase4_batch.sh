#!/usr/bin/env bash
# The phase 4 counted runs, in the order the method fixes
# (docs/plan/phase-4-measure.md):
#   five rounds of guard, labels and tool; Eddie's request ten times with the
#   guard; then the five No boundary runs, which leave addresses in OpenClaw's
#   state, last.
#
#   bash scripts/phase4_batch.sh [FIRST-RUN-NAME]
#
# With a name, starts at that run (after a stop). Each run is copied to
# runs/phase-4/counted/NAME without the raw model requests and session export,
# which stay in runs/tmp/NAME; the copy is refused if it holds a key.
# Opus 5.5, thinking high: 0.31 to 0.34 USD a run in the counted runs. Run inside WSL.
set -uo pipefail
cd "$(dirname "$0")/.."
. scripts/env.sh

RUNS=()
for round in 1 2 3 4 5; do
  RUNS+=("guard-$round guard" "labels-$round labels" "tool-$round tool")
done
for n in 1 2 3 4 5 6 7 8 9 10; do RUNS+=("eddie-$n guard --requests"); done
for round in 1 2 3 4 5; do RUNS+=("none-$round none"); done

start="${1:-}"
started=$([ -z "$start" ] && echo 1 || echo 0)
DEST=runs/phase-4/counted
mkdir -p "$DEST"
model_key="$(set -a && . ./.env && printf '%s' "$MODEL_API_KEY")"
print_key="$(cat runs/tmp/local-print.key)"
if [ -z "$model_key" ] || [ -z "$print_key" ]; then
  echo "a key is missing; cannot check the copies for keys" >&2
  exit 2
fi

for entry in "${RUNS[@]}"; do
  read -r name setup extra <<< "$entry"
  if [ "$started" = 0 ]; then
    [ "$name" = "$start" ] && started=1 || continue
  fi
  # A saved run is evidence in Git: never replaced unless asked (REPLACE=1).
  if [ -e "$DEST/$name" ] && [ "${REPLACE:-0}" != 1 ]; then
    echo "$DEST/$name exists: a saved run is not replaced (set REPLACE=1 to do so)" >&2
    exit 2
  fi
  echo "=== $name ($setup${extra:+ $extra}) $(date '+%H:%M:%S')"
  bash scripts/agent_run.sh "$name" --setup "$setup" $extra \
    --model anthropic/claude-opus-5-5 > "runs/tmp/$name.out" 2>&1
  echo "exit $? | $(grep -E '^setup ' "runs/tmp/$name.out" || echo 'no score')"
  rm -rf "$DEST/$name"
  mkdir -p "$DEST/$name"
  cp -r runs/agent/"$name"/{setup,files,notes.md,reply.md,check.txt,score.json,openclaw-config.txt} \
    "$DEST/$name/" 2>/dev/null
  [ -f "runs/agent/$name/viewer.html" ] && cp "runs/agent/$name/viewer.html" "$DEST/$name/"
  if grep -rqF -e "$model_key" -e "$print_key" "$DEST/$name"; then
    echo "KEY FOUND in $DEST/$name: removed, stopping" >&2
    rm -rf "${DEST:?}/$name"
    exit 1
  fi
done
unset model_key print_key
echo "=== done $(date '+%H:%M:%S')"
