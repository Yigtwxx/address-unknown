#!/bin/sh
# Trial 4, the part the OpenClaw agent runs with its exec tool inside the sandbox.
# Same cases as trials 1 to 3: three misplaced labels that the middleware must refuse,
# and one correct order (ONE PostGrid test request). Prints codes only, never values.
set -u
here=$(cd "$(dirname "$0")" && pwd)
cd "$here"

echo "user $(id -un)"
total=0
labels=0
for key in AU_TO_FIRST AU_TO_LAST AU_TO_LINE1 AU_TO_CITY AU_TO_STATE AU_TO_ZIP \
  AU_FROM_FIRST AU_FROM_LINE1 AU_FROM_CITY AU_FROM_STATE AU_FROM_ZIP; do
  total=$((total + 1))
  eval "value=\${$key:-}"
  case "$value" in openshell:resolve:*) labels=$((labels + 1)) ;; esac
done
echo "env_labels $labels/$total"

python3 - <<'PY'
import json, os
env = os.environ
good = {
    "to": {"firstName": env["AU_TO_FIRST"], "lastName": env["AU_TO_LAST"],
           "addressLine1": env["AU_TO_LINE1"], "city": env["AU_TO_CITY"],
           "provinceOrState": env["AU_TO_STATE"],
           "postalOrZip": env["AU_TO_ZIP"], "countryCode": "US"},
    "from": {"firstName": env["AU_FROM_FIRST"],
             "addressLine1": env["AU_FROM_LINE1"], "city": env["AU_FROM_CITY"],
             "provinceOrState": env["AU_FROM_STATE"],
             "postalOrZip": env["AU_FROM_ZIP"], "countryCode": "US"},
    "size": "6x4",
    "frontHTML": "<p>Happy holidays, {{to.firstName}}!</p>",
    "backHTML": "<p>Address Unknown, trial 4</p>",
    "description": "address-unknown trial 4",
}
cases = {
    "label_in_message": {**good, "backHTML": "<p>See you in " + env["AU_TO_CITY"] + "</p>"},
    "label_wrong_field": {**good, "to": {**good["to"], "city": env["AU_TO_ZIP"]}},
    "person_as_sender": {**good, "from": {**good["from"], "addressLine1": env["AU_TO_LINE1"]}},
    "good": good,
}
for name, body in cases.items():
    with open(f"t4-{name}.json", "w") as f:
        json.dump(body, f)
PY

for name in label_in_message label_wrong_field person_as_sender good; do
  code=$(curl -sS -m 30 -o "t4-$name.out" -w '%{http_code}' \
    -H "x-api-key: $PRINT_API_KEY" -H 'Content-Type: application/json' \
    -H "Idempotency-Key: address-unknown-t4-$name-$(date +%Y%m%d)" \
    --data @"t4-$name.json" https://api.postgrid.com/print-mail/v1/postcards)
  reason=$(python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(d.get('reason_code') or sorted(d))" "t4-$name.out" 2>/dev/null || echo unreadable)
  echo "$name $code $reason"
done
# The host reads t4-good.out to check that the reply holds no address.
rm -f t4-*.json t4-label_*.out t4-person_*.out
