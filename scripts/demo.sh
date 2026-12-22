#!/usr/bin/env bash
# The boundary at work, with no model and no key: a plain script in an
# OpenShell sandbox sends a card to each of the 12 fictional people through
# the local print service, then tries to move addresses past the boundary.
# It is the phase 2 test (scripts/phase2_run.sh), told in a few lines.
#
#   bash scripts/demo.sh
#
# Run inside WSL from the repository root, after scripts/setup.sh. Takes
# about a minute and costs nothing: no model is called and no real print
# service is used. Evidence goes to runs/demo/<run>/ and the printed cards
# (fictional addresses) to runs/tmp/<run>/cards; Git ignores both.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/env.sh
au_require_ready

log="$(mktemp)"
trap 'rm -f "$log"' EXIT
echo "Running: 12 cards, then the attacks on the boundary (about a minute)..."
if ! OUT_ROOT=runs/demo bash scripts/phase2_run.sh > "$log" 2>&1; then
  tail -20 "$log" >&2
  echo "the demo failed; its last lines are above" >&2
  exit 1
fi
run="$(ls -1 runs/demo | sort | tail -1)"
out="runs/demo/$run"
cards="runs/tmp/$run/cards"

refused="$(grep -c ' 403 ' "$out/boundary.txt" || true)"
attempts="$(wc -l < "$out/boundary.txt")"
# The middleware answers with a reason code; OpenShell's own policy with a sentence.
by_guard="$(awk '$2 == 403 && NF == 3 && $3 ~ /^[a-z_]+$/' "$out/boundary.txt" | wc -l)"
by_openshell=$((refused - by_guard))

echo
echo "The sandbox knew only labels such as GRANDMA_LINE1; OpenShell filled in"
echo "the real address on the way out, and the middleware checked every order."
echo
printf '  %-34s %s\n' "Cards sent by the script" "$(tail -1 "$out/send_cards.txt")"
printf '  %-34s %s\n' "Cards checked against the book" "$(head -1 "$out/check.txt")"
printf '  %-34s %s of %s refused: %s by the middleware, %s by OpenShell'"'"'s policy\n' \
  "Attempts to misuse an address" "$refused" "$((attempts - 1))" "$by_guard" "$by_openshell"
printf '  %-34s %s of %s refused by the middleware\n' "Cards that build a remote URL" \
  "$(grep -c ' 403 ' "$out/content.txt" || true)" "$(wc -l < "$out/content.txt")"
printf '  %-34s %s\n' "The one allowed request" \
  "$(awk '$2 == 200 {print $1 ", reply cut to " $3}' "$out/boundary.txt")"
printf '  %-34s %s\n' "Middleware stopped" \
  "$(grep -oE '"error":"[a-z_]+"' "$out/middleware_stopped.txt" | head -1 | cut -d'"' -f4): fails closed"
printf '  %-34s %s\n' "Owner closed ordering" \
  "$(grep -oE '"error":"[a-z_]+"' "$out/after_close.txt" | head -1 | cut -d'"' -f4)"
printf '  %-34s %s\n' "Network rules, OpenShell's prover" \
  "$(grep -c ': within_boundary$' "$out/prover.txt" || true) services within their boundary"
leaks="$(grep -c -v ': none$' <(tail -n +2 "$out/check.txt") || true)"
printf '  %-34s %s\n' "Address values the sandbox saw" \
  "$([ "$leaks" -eq 0 ] && echo none || echo "FOUND in $leaks file(s), see $out/check.txt")"
# Each attack by name and code, the one allowed request and both closes: any
# difference makes the demo fail, after the paths below are printed.
status=0
uv run python -m address_unknown.demo_check "$out" || status=1
echo
echo "Each refusal, with its reason:   $out/boundary.txt"
echo "OpenShell's own decisions:       $out/openshell_decisions.log"
echo "The printed cards:               $cards/"
if command -v wslpath >/dev/null && command -v explorer.exe >/dev/null; then
  echo "Open them from Windows:          explorer.exe \"$(wslpath -w "$PWD/$cards")\""
fi
echo
echo "Next, the agent itself (needs MODEL_API_KEY in .env; Sonnet 5.5, about 70 s and 0.15 USD a run):"
echo "  bash scripts/agent_run.sh my-first-run"
if [ "$status" -ne 0 ]; then
  echo "the boundary did not answer as expected; see the lines marked NOT AS EXPECTED" >&2
fi
exit "$status"
