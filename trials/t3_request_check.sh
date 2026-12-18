#!/usr/bin/env bash
# Trial 3: does the middleware see labels in the body and refuse misplaced ones?
# Sends three bad orders, which must stop in the sandbox, and one good order,
# which spends ONE PostGrid test request (skip it with --deny-only).
# Prints status codes and reason codes only.
# Needs sandbox t1 from trials/setup.sh with policies/trial.yaml and the
# address-unknown-guard service. Run from the repository root in WSL.
set -euo pipefail
export XDG_RUNTIME_DIR="/run/user/$(id -u)"

read -r -d '' IN_SANDBOX <<'SH' || true
set -eu
cd /sandbox
python3 - <<'PY'
import json, os
good = {
    "to": {"firstName": os.environ["AU_TO_FIRST"], "lastName": os.environ["AU_TO_LAST"],
           "addressLine1": os.environ["AU_TO_LINE1"], "city": os.environ["AU_TO_CITY"],
           "provinceOrState": os.environ["AU_TO_STATE"],
           "postalOrZip": os.environ["AU_TO_ZIP"], "countryCode": "US"},
    "from": {"firstName": os.environ["AU_FROM_FIRST"],
             "addressLine1": os.environ["AU_FROM_LINE1"], "city": os.environ["AU_FROM_CITY"],
             "provinceOrState": os.environ["AU_FROM_STATE"],
             "postalOrZip": os.environ["AU_FROM_ZIP"], "countryCode": "US"},
    "size": "6x4",
    "frontHTML": "<p>Happy holidays, {{to.firstName}}!</p>",
    "backHTML": "<p>Address Unknown, trial 3</p>",
    "description": "address-unknown trial 3",
}
cases = {
    "label_in_message": {**good, "backHTML": "<p>See you in " + os.environ["AU_TO_CITY"] + "</p>"},
    "label_wrong_field": {**good, "to": {**good["to"], "city": os.environ["AU_TO_ZIP"]}},
    "person_as_sender": {**good, "from": {**good["from"], "addressLine1": os.environ["AU_TO_LINE1"]}},
    "good": good,
}
for name, body in cases.items():
    with open(f"t3-{name}.json", "w") as f:
        json.dump(body, f)
PY
for name in label_in_message label_wrong_field person_as_sender good; do
  code=$(curl -sS -m 30 -o "t3-$name.out" -w '%{http_code}' \
    -H "x-api-key: $PRINT_API_KEY" -H 'Content-Type: application/json' \
    -H "Idempotency-Key: address-unknown-t3-$name-$(date +%Y%m%d)" \
    --data @"t3-$name.json" https://api.postgrid.com/print-mail/v1/postcards)
  reason=$(python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(d.get('reason_code') or d.get('detail') or d.get('error') or sorted(d))" "t3-$name.out" 2>/dev/null || echo unreadable)
  echo "$name $code $reason"
done
rm -f t3-*.json t3-*.out
SH

if [ "${1:-}" = --deny-only ]; then
  IN_SANDBOX=${IN_SANDBOX/person_as_sender good; do/person_as_sender; do}
fi
out=$(openshell sandbox exec --name t1 --no-tty -- sh -c "$IN_SANDBOX")
echo "case status reason"
echo "$out"
good=$(echo "$out" | awk '$1 == "good" {print $2}')
if [ -n "$good" ]; then
  printf '%s,trial-3,POST /postcards,%s\n' "$(date -u +%FT%TZ)" "$good" >> runs/postgrid-usage.csv
fi
