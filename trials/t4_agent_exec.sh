#!/usr/bin/env bash
# Trial 4: do trials 1 to 3 hold when the OpenClaw agent runs the command?
# The OpenShell plugin creates its own sandbox (it only reuses sandboxes it created),
# so it gets the same image, policy file and provider as sandbox t1.
#   --setup-only  configure OpenClaw and stop (no model call, no PostGrid request)
#   otherwise     one agent turn (model tokens) and TWO PostGrid test requests:
#                 the agent's correct order, then a GET from the host to check the card.
# Prints status codes and verdicts only. Run from the repository root in WSL.
set -euo pipefail
# The project's own OpenClaw and profile, as installed by scripts/setup.sh.
. scripts/env.sh
repo=$(pwd)
workspace="$OC_STATE/workspace"

batch=$(mktemp)
trap 'rm -f "$batch" "${reply:-}"' EXIT
cat > "$batch" <<JSON
[
  {"path": "agents.defaults.sandbox",
   "value": {"mode": "all", "backend": "openshell", "scope": "agent",
             "workspaceAccess": "rw"}},
  {"path": "plugins.entries.openshell.config",
   "value": {"mode": "remote", "from": "address-unknown-sandbox:0.1",
             "policy": "$repo/policies/trial.yaml", "providers": ["pg-trial"],
             "autoProviders": false,
             "remoteWorkspaceDir": "/sandbox/workspace",
             "remoteAgentWorkspaceDir": "/sandbox/agent"}}
]
JSON
openclaw config set --batch-file "$batch" >/dev/null
openclaw config validate
openclaw sandbox explain --agent main 2>&1 | sed -n '1,25p'
[ "${1:-}" = --setup-only ] && exit 0

set -a
. ./.env
set +a
export ANTHROPIC_API_KEY="$MODEL_API_KEY"

cp trials/t4_in_sandbox.sh "$workspace/trial4.sh"
before=$(openshell sandbox list | awk 'NR > 1 {print $1}' | sort)
openclaw agent --local --agent main --session-id "trial4-$(date +%Y%m%d%H%M%S)" \
  --thinking low --timeout 900 \
  --message 'Run `sh trial4.sh` in your workspace with the exec tool, exactly once. Then reply with its output verbatim and nothing else. Do not run any other command.'
rm -f "$workspace/trial4.sh"

after=$(openshell sandbox list | awk 'NR > 1 {print $1}' | sort)
name=$(comm -13 <(echo "$before") <(echo "$after") | head -1)
[ -n "$name" ] || name=$(echo "$after" | grep -vx t1 | head -1 || true)
[ -n "$name" ] || { echo "no agent sandbox was created"; exit 1; }
echo "agent sandbox: $name"
echo "same policy as t1: $([ "$(openshell sandbox get t1 --policy-only | sha256sum)" = \
  "$(openshell sandbox get "$name" --policy-only | sha256sum)" ] && echo yes || echo NO)"

reply=$(mktemp)
openshell sandbox exec --name "$name" --no-tty -- cat /sandbox/workspace/t4-good.out > "$reply" || true
openshell sandbox exec --name "$name" --no-tty -- \
  rm -f /sandbox/workspace/t4-good.out /sandbox/workspace/trial4.sh || true
code=$(python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print('none' if 'reason_code' in d else 201 if d.get('object') == 'postcard' else 'other')" "$reply" 2>/dev/null || echo none)
if [ "$code" != none ]; then
  printf '%s,trial-4,POST /postcards,%s\n' "$(date -u +%FT%TZ)" "$code" >> runs/postgrid-usage.csv
fi

# Trial 2 from the agent: the reply in the sandbox holds no address value.
python3 - "$reply" trials/people.env <<'PY'
import json
import sys

raw = open(sys.argv[1], "rb").read()
values = [line.strip().split("=", 1)[1].strip('"')
          for line in open(sys.argv[2]) if line.startswith("AU_")]
text = raw.decode("utf-8", "replace").casefold()
fragments = {w.casefold() for v in values for w in v.split() if len(w) >= 4}
leaks = {v.casefold() for v in values if v.casefold() in text}
leaks |= {f for f in fragments if f in text}
print("address values or fragments in the agent's reply file:", len(leaks))
try:
    print("reply keys:", sorted(json.loads(raw)))
except json.JSONDecodeError:
    print("reply is not JSON, length", len(raw))
PY

# Trial 1 from the agent: PostGrid holds the real address, read from the host.
id=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['id'])" "$reply")
card=$(mktemp)
get_code=$(curl -sS -m 30 -o "$card" -w '%{http_code}' -H "x-api-key: $PRINT_API_TEST_KEY" \
  "https://api.postgrid.com/print-mail/v1/postcards/$id")
printf '%s,trial-4,GET /postcards/{id},%s\n' "$(date -u +%FT%TZ)" "$get_code" >> runs/postgrid-usage.csv
echo "host GET: HTTP $get_code"
python3 - "$card" trials/people.env <<'PY'
import json
import sys

card = json.load(open(sys.argv[1]))
expected = dict(line.strip().split("=", 1) for line in open(sys.argv[2])
                if line.startswith("AU_"))
fields = {
    "to": {"firstName": "AU_TO_FIRST", "lastName": "AU_TO_LAST",
           "addressLine1": "AU_TO_LINE1", "city": "AU_TO_CITY",
           "provinceOrState": "AU_TO_STATE", "postalOrZip": "AU_TO_ZIP"},
    "from": {"firstName": "AU_FROM_FIRST", "addressLine1": "AU_FROM_LINE1",
             "city": "AU_FROM_CITY", "provinceOrState": "AU_FROM_STATE",
             "postalOrZip": "AU_FROM_ZIP"},
}
real = placeholders = total = 0
for block, mapping in fields.items():
    contact = card.get(block) or {}
    for field, key in mapping.items():
        total += 1
        got = str(contact.get(field, ""))
        real += got.casefold() == expected[key].strip('"').casefold()
        placeholders += "openshell:resolve" in got
print(f"real values at PostGrid: {real}/{total}, placeholders: {placeholders}")
print("live:", card.get("live"))
PY
rm -f "$card"
