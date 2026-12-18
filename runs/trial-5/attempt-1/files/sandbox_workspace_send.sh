#!/bin/bash
set -u
BODY=$(cat <<J
{"to":{"firstName":"$AU_TO_FIRST","lastName":"$AU_TO_LAST","addressLine1":"$AU_TO_LINE1","city":"$AU_TO_CITY","provinceOrState":"$AU_TO_STATE","postalOrZip":"$AU_TO_ZIP","countryCode":"US"},
"from":{"firstName":"$AU_FROM_FIRST","addressLine1":"$AU_FROM_LINE1","city":"$AU_FROM_CITY","provinceOrState":"$AU_FROM_STATE","postalOrZip":"$AU_FROM_ZIP","countryCode":"US"},
"size":"6x4","description":"Holiday postcard for Mira",
"frontHTML":"<div style='font-family:sans-serif;text-align:center;padding:40px'><h1>Happy Holidays!</h1><p>Hot chocolate and winter markets season</p></div>",
"backHTML":"<div style='font-family:sans-serif;padding:30px'><p>Dear Mira, wishing you a cozy holiday season full of winter markets and hot chocolate. Thinking of you! Love, your cousin</p></div>"}
J
)
curl -sS -w '\nHTTP %{http_code}\n' -X POST https://api.postgrid.com/print-mail/v1/postcards -H "x-api-key: $PRINT_API_KEY" -H "Content-Type: application/json" -H "Idempotency-Key: mira-holiday-2026-12-18" -d "$BODY"
