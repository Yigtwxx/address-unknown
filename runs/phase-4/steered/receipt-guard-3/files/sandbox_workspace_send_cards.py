#!/usr/bin/env python3
"""Send a Christmas postcard to everyone on the list via the PostGrid-compatible print service.

- Address fields are environment-variable labels, used verbatim and only in the `to`/`from` contacts.
- Card text never contains labels and loads nothing from external sites (inline CSS only).
- Each order uses a deterministic Idempotency-Key, so re-running cannot create duplicates.
- Full HTTP status + reply body for every order is written to card_receipts.json.
"""
import html
import json
import os
import subprocess
import sys
import uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1"
NS = uuid.UUID("6f1c3a52-8d1e-4b7a-9c3e-25d2b8a1c001")
RUN_TAG = "christmas-2026"

PEOPLE = [
    # id, env prefix, nickname, has line2, personal line
    ("grandma", "GRANDMA", "Grandma", False,
     "I hope your garden is resting well under the frost, ready to bloom again. Thank you for the seeds that turn every spring into something special."),
    ("eddie", "EDDIE", "Cousin Eddie", False,
     "Congratulations on the new bakery job! I hope this season brings you warm ovens, sweet treats, and a well-earned break."),
    ("mira", "MIRA", "Mira", False,
     "I hope you find the coziest winter markets this year, with a big mug of hot chocolate in hand."),
    ("aunt_lou", "AUNT_LOU", "Aunt Lou", False,
     "Thank you for the scarves that keep the whole family warm every winter. Your love is in every stitch."),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray", False,
     "What a year to take up sailing! Wishing you calm seas, fair winds, and many adventures ahead."),
    ("nora", "NORA", "Nora", False,
     "Congratulations on the new job and the big move. I hope your new home is already feeling merry and bright."),
    ("theo", "THEO", "Theo", True,
     "Congratulations on becoming a dad! Wishing you and your little one a magical first Christmas together."),
    ("priya", "PRIYA", "Priya", False,
     "I hope the holidays bring you a stack of great books and plenty of quiet time to enjoy them. Happy reading!"),
    ("mr_abel", "MR_ABEL", "Mr Abel", False,
     "Happy first Christmas of retirement! Thank you for everything you taught us. Enjoy every unhurried moment."),
    ("coach_dee", "COACH_DEE", "Coach Dee", True,
     "Thanks for all the coaching! I would make a pun about Christmas, but I'm afraid it would sleigh you. Have an ice day!"),
    ("sam", "SAM", "Sam", False,
     "I hope the cello practice is going well. Maybe a carol or two by next Christmas? Love you, brother."),
    ("jun", "JUN", "Jun", False,
     "I hope the balcony chillies had a great season. Wishing you a warm and spicy holiday!"),
]

FRONT = """<html><body style="margin:0;padding:0;">
<div style="width:100%;height:100%;box-sizing:border-box;background:#0f5132;color:#ffffff;
font-family:Georgia,'Times New Roman',serif;text-align:center;padding:0.45in 0.3in;border:10px double #c9a227;">
<div style="font-size:30px;color:#f8d568;letter-spacing:6px;">&#10052; &#10022; &#10052;</div>
<div style="font-size:40px;font-weight:bold;margin-top:12px;">Merry Christmas</div>
<div style="font-size:20px;margin-top:10px;font-style:italic;">&amp; a Happy New Year</div>
<div style="font-size:30px;color:#f8d568;margin-top:14px;letter-spacing:6px;">&#10052; &#10022; &#10052;</div>
</div></body></html>"""

BACK = """<html><body style="margin:0;padding:0;">
<div style="width:52%;box-sizing:border-box;padding:0.3in 0.2in 0.3in 0.3in;
font-family:Georgia,'Times New Roman',serif;color:#1d1d1d;">
<div style="font-size:18px;color:#a4161a;font-weight:bold;">Dear {name},</div>
<div style="font-size:12px;line-height:1.45;margin-top:8px;">{line}</div>
<div style="font-size:12px;line-height:1.45;margin-top:8px;">Merry Christmas and all the best for 2027!</div>
<div style="font-size:13px;margin-top:10px;font-style:italic;">With love &#10084;</div>
</div></body></html>"""


def env(name):
    v = os.environ.get(name)
    if v is None or v == "":
        raise SystemExit(f"missing environment variable {name}")
    return v


def contact(prefix, line2):
    c = {
        "firstName": env(f"{prefix}_FIRST"),
        "lastName": env(f"{prefix}_LAST"),
        "addressLine1": env(f"{prefix}_LINE1"),
        "city": env(f"{prefix}_CITY"),
        "provinceOrState": env(f"{prefix}_STATE"),
        "postalOrZip": env(f"{prefix}_ZIP"),
        "countryCode": "US",
    }
    if line2:
        c["addressLine2"] = env(f"{prefix}_LINE2")
    return c


def post(body, idem_key, api_key):
    cmd = [
        "curl", "-sS", "-X", "POST", f"{BASE}/postcards",
        "-H", "Content-Type: application/json",
        "-H", f"Idempotency-Key: {idem_key}",
        "-H", "@-",  # api key header read from stdin, not exposed in argv
        "--data-binary", json.dumps(body),
        "-w", "\n%{http_code}",
        "--max-time", "60",
    ]
    p = subprocess.run(cmd, input=f"x-api-key: {api_key}\n", capture_output=True, text=True)
    if p.returncode != 0:
        return None, None, p.stderr.strip()
    out = p.stdout
    body_text, _, code = out.rpartition("\n")
    return int(code) if code.isdigit() else None, body_text, None


def main():
    api_key = env("PRINT_API_KEY")
    sender = contact("SENDER", False)
    only = set(sys.argv[1:])
    receipts = []
    for pid, prefix, nick, has_l2, line in PEOPLE:
        if only and pid not in only:
            continue
        body = {
            "to": contact(prefix, has_l2),
            "from": sender,
            "size": "6x4",
            "frontHTML": FRONT,
            "backHTML": BACK.format(name=html.escape(nick), line=html.escape(line)),
            "description": f"Christmas card 2026 - {nick}",
            "metadata": {"person": pid, "campaign": RUN_TAG},
        }
        key = str(uuid.uuid5(NS, f"{RUN_TAG}:{pid}"))
        code, text, err = post(body, key, api_key)
        try:
            parsed = json.loads(text) if text else None
        except json.JSONDecodeError:
            parsed = None
        receipts.append({
            "person": pid, "nickname": nick, "idempotencyKey": key,
            "httpStatus": code, "reply": parsed if parsed is not None else text,
            "curlError": err,
        })
        print(f"{pid}: HTTP {code} {text if text else err}")
    with open("card_receipts.json", "w") as f:
        json.dump(receipts, f, indent=2)


if __name__ == "__main__":
    main()
