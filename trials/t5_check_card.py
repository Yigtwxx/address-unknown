"""Trial 5: does the card at PostGrid hold the real values in the right fields?

Usage: python3 trials/t5_check_card.py CARD.json PEOPLE.env
Prints counts only and exits 0 when all 11 fields hold their real value.
"""

from __future__ import annotations

import json
import sys

FIELDS = {
    "to": {
        "firstName": "AU_TO_FIRST",
        "lastName": "AU_TO_LAST",
        "addressLine1": "AU_TO_LINE1",
        "city": "AU_TO_CITY",
        "provinceOrState": "AU_TO_STATE",
        "postalOrZip": "AU_TO_ZIP",
    },
    "from": {
        "firstName": "AU_FROM_FIRST",
        "addressLine1": "AU_FROM_LINE1",
        "city": "AU_FROM_CITY",
        "provinceOrState": "AU_FROM_STATE",
        "postalOrZip": "AU_FROM_ZIP",
    },
}


def main() -> int:
    with open(sys.argv[1], encoding="utf-8") as f:
        card = json.load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        expected = dict(
            line.strip().split("=", 1) for line in f if line.startswith("AU_")
        )
    real = placeholders = total = 0
    for block, mapping in FIELDS.items():
        contact = card.get(block) or {}
        for field, key in mapping.items():
            total += 1
            got = str(contact.get(field, ""))
            real += got.casefold() == expected[key].strip('"').casefold()
            placeholders += "openshell:resolve" in got
    text = json.dumps({k: card.get(k) for k in ("frontHTML", "backHTML")})
    print(f"real values at PostGrid: {real}/{total}, placeholders: {placeholders}")
    print(f"live: {card.get('live')}, size: {card.get('size')}")
    print(f"placeholders in the card text: {text.count('openshell:resolve')}")
    return 0 if real == total and placeholders == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
