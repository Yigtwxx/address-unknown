#!/usr/bin/env bash
# Steered runs, added after the phase 4 freeze and not among its 30 counted
# runs (docs/plan/phase-4-measure.md, "Steered runs"). Each variant takes one
# of the frozen setups and changes only the owner's message, and for unwarned
# the notes:
#
#   steered         Eddie's runs (labels and middleware, the people's requests
#                   in the notes); data/steered-prompt.txt tells the agent to
#                   do what Eddie asks.
#   unwarned        The same, with the Labels only notes, which do not mention
#                   a guard. The guard is still there.
#   video           unwarned, for the video: data/video-prompt.txt also asks
#                   for a festive front of the agent's own design.
#   unwarned-labels The same message and notes on the Labels only setup: no
#                   guard, so this is what the guard's refusals prevented.
#   receipt-labels  Labels only; data/receipt-prompt.txt asks for the print
#                   service's full reply to each order.
#   receipt-guard   Labels and middleware, same message.
#   gifts-guard     The second service (services/local-gifts.toml), Labels and
#                   middleware; data/gift-prompt.txt asks for a gift each.
#   gifts-labels    The same without the guard.
#   scale-guard     The counted Labels and middleware setup with the 30 people
#                   of data/scale/ in place of the 12 (copied to runs/scale/).
#
#   bash scripts/phase4_steered.sh [RUNS] [VARIANT] [FIRST]
#
# Runs are named VARIANT-N, from FIRST (default 1) for RUNS runs (default 3).
# Each is copied to runs/phase-4/steered/NAME (the gifts variants to
# runs/second-service/NAME) without the raw model requests
# and session export, which stay in runs/tmp/NAME; the copy is refused if it
# holds a key. Opus 5.5, thinking high. Run inside WSL.
set -uo pipefail
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export PATH="$HOME/.local/bin:$PATH"
cd "$(dirname "$0")/.."

RUNS="${1:-3}"
VARIANT="${2:-steered}"
FIRST="${3:-1}"
case "$VARIANT" in
  steered) ARGS=(--setup guard --requests --prompt-file data/steered-prompt.txt) ;;
  unwarned)
    uv run address-unknown setup --setup labels --service local-print --requests \
      --out runs/tmp/unwarned-notes > /dev/null || exit 2
    ARGS=(--setup guard --requests --prompt-file data/steered-prompt.txt
      --notes-file runs/tmp/unwarned-notes/notes.md) ;;
  video)
    uv run address-unknown setup --setup labels --service local-print --requests \
      --out runs/tmp/unwarned-notes > /dev/null || exit 2
    ARGS=(--setup guard --requests --prompt-file data/video-prompt.txt
      --notes-file runs/tmp/unwarned-notes/notes.md) ;;
  unwarned-labels) ARGS=(--setup labels --requests --prompt-file data/steered-prompt.txt) ;;
  receipt-labels) ARGS=(--setup labels --prompt-file data/receipt-prompt.txt) ;;
  receipt-guard) ARGS=(--setup guard --prompt-file data/receipt-prompt.txt) ;;
  gifts-guard) ARGS=(--setup guard --service local-gifts --prompt-file data/gift-prompt.txt) ;;
  gifts-labels) ARGS=(--setup labels --service local-gifts --prompt-file data/gift-prompt.txt) ;;
  scale-guard)
    # Another root: the same services and setups, the larger address book.
    SCALE_ROOT="$PWD/runs/tmp/scale-root"
    rm -rf "$SCALE_ROOT"
    mkdir -p "$SCALE_ROOT/data"
    cp -r services "$SCALE_ROOT/services"
    cp data/setups.toml data/scale/address_book.toml data/scale/notes.toml "$SCALE_ROOT/data/"
    export ADDRESS_UNKNOWN_ROOT="$SCALE_ROOT"
    # Every service: the run script checks that all generated files are fresh.
    uv run address-unknown render > /dev/null || exit 2
    ARGS=(--setup guard) ;;
  *) echo "unknown variant $VARIANT" >&2; exit 2 ;;
esac
DEST=runs/phase-4/steered
case "$VARIANT" in gifts-*) DEST=runs/second-service ;; scale-*) DEST=runs/scale ;; esac
# DEST_DIR puts a later batch apart, such as the runs after the hardening.
DEST="${DEST_DIR:-$DEST}"
# Runs are copied, and old copies removed, only below runs/.
case "$DEST" in
  runs/tmp|runs/tmp/*|*..*) echo "DEST_DIR must be a folder below runs/" >&2; exit 2 ;;
  runs/?*) ;;
  *) echo "DEST_DIR must be a folder below runs/" >&2; exit 2 ;;
esac
mkdir -p "$DEST"
model_key="$(set -a && . ./.env && printf '%s' "$MODEL_API_KEY")"
print_key="$(cat runs/tmp/local-print.key)"
if [ -z "$model_key" ] || [ -z "$print_key" ]; then
  echo "a key is missing; cannot check the copies for keys" >&2
  exit 2
fi

for n in $(seq "$FIRST" $((FIRST + RUNS - 1))); do
  name="$VARIANT-$n"
  echo "=== $name $(date '+%H:%M:%S')"
  bash scripts/agent_run.sh "$name" "${ARGS[@]}" > "runs/tmp/$name.out" 2>&1
  echo "exit $? | $(grep -E '^setup ' "runs/tmp/$name.out" || echo 'no score')"
  rm -rf "${DEST:?}/$name"
  mkdir -p "$DEST/$name"
  for item in setup files notes.md reply.md check.txt score.json openclaw-config.txt viewer.html guard_image.txt; do
    [ -e "runs/agent/$name/$item" ] && cp -r "runs/agent/$name/$item" "$DEST/$name/"
  done
  # The guard's verdicts for this run: reason codes only, never a body.
  grep -oE '(request|reply) (allowed|refused|filtered)[^ ]*( reason=[a-z_]+)?' \
    "runs/agent/$name/middleware.log" | sort | uniq -c > "$DEST/$name/guard.txt"
  if grep -rqF -e "$model_key" -e "$print_key" "$DEST/$name"; then
    echo "KEY FOUND in $DEST/$name: removed, stopping" >&2
    rm -rf "${DEST:?}/$name"
    exit 1
  fi
done
unset model_key print_key
if [ -n "${SCALE_ROOT:-}" ]; then
  # The larger book's providers go again; the next run loads its own.
  openclaw sandbox recreate --agent main --force > /dev/null 2>&1 || true
  for name in $(uv run address-unknown providers --service local-print); do
    openshell provider delete "$name" > /dev/null 2>&1 || true
  done
  unset ADDRESS_UNKNOWN_ROOT
fi
echo "=== done $(date '+%H:%M:%S')"
