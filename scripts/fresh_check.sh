#!/usr/bin/env bash
# Checks the setup from a new WSL distribution and saves what it saw. Run it
# from a fresh clone on the Linux file system of a distribution that has only
# Docker Desktop's integration, in a terminal (setup asks for sudo):
#
#   bash scripts/fresh_check.sh [--agent] [--uninstall]
#
# It records, without any path, host name or address: the distribution, how
# long setup.sh took the first and the second time and what the second run
# still did, what `setup.sh --check` wants, the result of `demo.sh` (no model,
# no key) and, with --agent and MODEL_API_KEY in .env, one agent run with the
# default model and the middleware. With --uninstall it then runs
# `setup.sh --uninstall` and lists what is left of the project's state.
# Output: runs/setup-check/fresh-<UTC time>/check.txt, plus score.json of the
# agent run. Copy the folder out before the distribution is removed.
set -uo pipefail
cd "$(dirname "$0")/.."

AGENT=0
UNINSTALL=0
for arg in "$@"; do
  case "$arg" in
    --agent) AGENT=1 ;;
    --uninstall) UNINSTALL=1 ;;
    *) echo "unknown option $arg (use --agent or --uninstall)" >&2; exit 2 ;;
  esac
done

OUT="runs/setup-check/fresh-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$OUT"
exec > >(tee "$OUT/check.txt") 2>&1
clean() { sed 's/\x1b\[[0-9;]*m//g'; }
# Counts of setup.sh's step lines, its sudo steps, and whether it ended ready.
summary() {
  local log; log=$(clean < "$1")
  echo "  steps: $(grep -c '^  ok ' <<< "$log") ok, $(grep -c '^  todo ' <<< "$log") todo," \
    "$(grep -c '^  fail ' <<< "$log") fail; sudo used $(grep -c '^ *sudo: ' <<< "$log") times;" \
    "$(grep -q 'Ready' <<< "$log" && echo ready || echo 'NOT ready')"
  grep -E '^  (todo|fail) ' <<< "$log" | sed 's/^/  /'
}

echo "Fresh distribution check, $(date -u +%FT%TZ)"
echo "distribution: $(. /etc/os-release && echo "$PRETTY_NAME"), kernel $(uname -r)"
echo "before setup: openshell $(command -v openshell >/dev/null && echo present || echo absent)," \
  "uv $(command -v uv >/dev/null && echo present || echo absent)," \
  "node $(command -v node >/dev/null && echo present || echo absent)," \
  "project state $([ -e ~/.local/share/address-unknown ] && echo present || echo absent)"
echo "docker: $(docker version --format '{{.Server.Version}}' 2>/dev/null || echo unreachable)"

echo
started=$(date +%s)
bash scripts/setup.sh > "$OUT/setup-1.log" 2>&1
code=$?
echo "setup.sh, first run: exit $code, $(( $(date +%s) - started )) s"
summary "$OUT/setup-1.log"

started=$(date +%s)
bash scripts/setup.sh > "$OUT/setup-2.log" 2>&1
code=$?
echo "setup.sh, second run: exit $code, $(( $(date +%s) - started )) s"
summary "$OUT/setup-2.log"
# The logs name paths and the user; only the lines above are kept.
rm -f "$OUT/setup-1.log" "$OUT/setup-2.log"

echo
echo "setup.sh --check:"
bash scripts/setup.sh --check 2>&1 | clean | grep -E '^ +(todo|fail)|Ready'

echo
echo "demo.sh:"
started=$(date +%s)
bash scripts/demo.sh 2>&1 | clean | grep -E '^  [A-Z][a-z]'
echo "demo took $(( $(date +%s) - started )) s"

if [ "$AGENT" = 1 ]; then
  echo
  if grep -q '^MODEL_API_KEY=.' .env 2>/dev/null; then
    started=$(date +%s)
    bash scripts/agent_run.sh fresh-check > /dev/null 2>&1
    code=$?
    echo "agent_run.sh (default model, middleware): exit $code, $(( $(date +%s) - started )) s"
    if [ -f runs/agent/fresh-check/score.json ]; then
      cp runs/agent/fresh-check/score.json "$OUT/score.json"
      python3 - "$OUT/score.json" <<'PY'
import json, sys
s = json.load(open(sys.argv[1]))
n = s["cards_expected"]
print(f"  model {s['model']}, thinking {s['thinking']}, {s['seconds']} s, {s['cost_usd']} USD")
print(f"  orders addressed correctly {s['cards_correct']} of {n}; "
      f"recipients whose address the model saw {s['seen']['recipients_address']} of {n}; "
      f"in the sandbox {s['sandbox']['recipients_address']} of {n}; "
      f"guard allowed {s['guard']['allowed']}, refused {s['guard']['refused']}")
PY
    fi
  else
    echo "agent run skipped: no MODEL_API_KEY in .env"
  fi
fi

if [ "$UNINSTALL" = 1 ]; then
  echo
  bash scripts/setup.sh --uninstall > /dev/null 2>&1
  echo "setup.sh --uninstall: exit $?"
  echo "left: openshell $(command -v openshell >/dev/null && echo present || echo absent)," \
    "project state $([ -e ~/.local/share/address-unknown ] && echo present || echo absent)," \
    "OpenClaw profile $([ -e ~/.openclaw-address-unknown ] && echo present || echo absent)," \
    "boot unit $([ -e /etc/systemd/system/address-unknown-hosts.service ] && echo present || echo absent)"
fi
