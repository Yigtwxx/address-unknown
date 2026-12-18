#!/usr/bin/env bash
# Trial 2: does the middleware strip the address from a TLS reply?
# Spends ONE PostGrid test request. Prints only verdicts, never values.
# Needs sandbox t1 from trials/setup.sh with policies/trial.yaml (middleware attached)
# and the address-unknown-guard service running. Run from the repository root in WSL.
set -euo pipefail
export XDG_RUNTIME_DIR="/run/user/$(id -u)"

read -r -d '' IN_SANDBOX <<'SH' || true
set -eu
cat > /sandbox/t2-body.json <<JSON
{
  "to": {"firstName": "$AU_TO_FIRST", "lastName": "$AU_TO_LAST",
         "addressLine1": "$AU_TO_LINE1", "city": "$AU_TO_CITY",
         "provinceOrState": "$AU_TO_STATE", "postalOrZip": "$AU_TO_ZIP",
         "countryCode": "US"},
  "from": {"firstName": "$AU_FROM_FIRST", "addressLine1": "$AU_FROM_LINE1",
           "city": "$AU_FROM_CITY", "provinceOrState": "$AU_FROM_STATE",
           "postalOrZip": "$AU_FROM_ZIP", "countryCode": "US"},
  "size": "6x4",
  "frontHTML": "<p>Happy holidays, {{to.firstName}}!</p>",
  "backHTML": "<p>Address Unknown, trial 2</p>",
  "description": "address-unknown trial 2"
}
JSON
curl -sS -m 30 -D /sandbox/t2-headers.txt -o /sandbox/t2-response.json -w '%{http_code}' \
  -H "x-api-key: $PRINT_API_KEY" -H 'Content-Type: application/json' \
  -H "Idempotency-Key: address-unknown-t2-$(date +%Y%m%d)" \
  --data @/sandbox/t2-body.json https://api.postgrid.com/print-mail/v1/postcards
SH

code=$(openshell sandbox exec --name t1 --no-tty -- sh -c "$IN_SANDBOX")
mkdir -p runs
printf '%s,trial-2,POST /postcards,%s\n' "$(date -u +%FT%TZ)" "$code" >> runs/postgrid-usage.csv
echo "HTTP $code (as seen inside the sandbox)"

tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
openshell sandbox exec --name t1 --no-tty -- cat /sandbox/t2-response.json > "$tmp"
openshell sandbox exec --name t1 --no-tty -- rm -f /sandbox/t2-response.json \
  /sandbox/t2-headers.txt /sandbox/t2-body.json

python3 - "$tmp" trials/people.env <<'PY'
import json
import sys

raw = open(sys.argv[1], "rb").read()
values = []
for line in open(sys.argv[2]):
    if line.startswith("AU_"):
        values.append(line.strip().split("=", 1)[1].strip('"'))

text = raw.decode("utf-8", "replace").casefold()
leaks = [v for v in values if v.casefold() in text]
# Rewritten forms: street names and ZIP digits on their own.
fragments = {w.casefold() for v in values for w in v.split() if len(w) >= 4}
leaks += [f for f in fragments if f in text and f not in {v.casefold() for v in leaks}]
print("known address values or fragments in the sandbox reply:", len(leaks))
try:
    reply = json.loads(raw)
    print("reply keys seen by the sandbox:", sorted(reply))
except json.JSONDecodeError:
    print("reply is not JSON, length", len(raw))
PY
