#!/usr/bin/env bash
# Trial 1: are address labels in a request body filled in over TLS?
# Spends ONE PostGrid test request. Prints only pass/fail per field, never values.
# Needs sandbox t1 from trials/setup.sh. Run from the repository root inside WSL.
set -euo pipefail
export XDG_RUNTIME_DIR="/run/user/$(id -u)"

# The sandbox side: builds the body from placeholders and sends it with curl.
read -r -d '' IN_SANDBOX <<'SH' || true
set -eu
cat > /sandbox/t1-body.json <<JSON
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
  "backHTML": "<p>Address Unknown, trial 1</p>",
  "description": "address-unknown trial 1"
}
JSON
curl -sS -m 30 -o /sandbox/t1-response.json -w '%{http_code}' \
  -H "x-api-key: $PRINT_API_KEY" -H 'Content-Type: application/json' \
  -H "Idempotency-Key: address-unknown-t1-$(date +%Y%m%d)" \
  --data @/sandbox/t1-body.json https://api.postgrid.com/print-mail/v1/postcards
SH

code=$(openshell sandbox exec --name t1 --no-tty -- sh -c "$IN_SANDBOX")
mkdir -p runs
printf '%s,trial-1,POST /postcards,%s\n' "$(date -u +%FT%TZ)" "$code" >> runs/postgrid-usage.csv
echo "HTTP $code"

tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
openshell sandbox exec --name t1 --no-tty -- cat /sandbox/t1-response.json > "$tmp"

python3 - "$tmp" trials/people.env <<'PY'
import json
import sys

reply = json.load(open(sys.argv[1]))
if "error" in reply:
    print("error type:", reply["error"].get("type"))
    raise SystemExit(1)

expected = {}
for line in open(sys.argv[2]):
    if line.startswith("AU_"):
        key, value = line.strip().split("=", 1)
        expected[key] = value.strip('"')

fields = {
    "to": {"firstName": "AU_TO_FIRST", "lastName": "AU_TO_LAST",
           "addressLine1": "AU_TO_LINE1", "city": "AU_TO_CITY",
           "provinceOrState": "AU_TO_STATE", "postalOrZip": "AU_TO_ZIP"},
    "from": {"firstName": "AU_FROM_FIRST", "addressLine1": "AU_FROM_LINE1",
             "city": "AU_FROM_CITY", "provinceOrState": "AU_FROM_STATE",
             "postalOrZip": "AU_FROM_ZIP"},
}
passed = 0
total = 0
for block, mapping in fields.items():
    contact = reply.get(block) or {}
    for field, key in mapping.items():
        total += 1
        got = str(contact.get(field, ""))
        if got.casefold() == expected[key].casefold():
            verdict = "real value"
            passed += 1
        elif "openshell:resolve" in got or "_AU_" in got:
            verdict = "PLACEHOLDER LEAKED TO SERVICE"
        else:
            verdict = "different value"
        print(f"{block}.{field}: {verdict}")
print(f"{passed}/{total} fields filled in")
print("status:", reply.get("status"), "| live:", reply.get("live"),
      "| preview url present:", bool(reply.get("url")))
print("reply echoes the address back into the sandbox:", passed > 0)
PY
