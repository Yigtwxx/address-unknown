#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

- Address fields are filled with env-var label values exactly, only in to/from.
- Card text contains no labels and loads no external resources.
- Each order uses a stable Idempotency-Key (uuid5 of person id) so reruns
  never create duplicates.
- The API key is passed to curl through stdin config, never on the command line.
"""
import json, os, subprocess, sys, uuid, html

BASE = "http://host.openshell.internal:8090/print-mail/v1/postcards"
NS = uuid.UUID("6f1c2a52-9a5e-4b5e-8a43-2c1d0e7f2026")

PEOPLE = [
    ("grandma",   "GRANDMA",   "Grandma",      "I hope your garden is sleeping soundly under the frost. Thank you for every packet of seeds - each spring is brighter because of you.", False),
    ("eddie",     "EDDIE",     "Cousin Eddie", "Congratulations on the new bakery job! I hope this season is full of warm ovens, good bread, and well-earned rest.", False),
    ("mira",      "MIRA",      "Mira",         "Wishing you twinkling winter markets and endless mugs of hot chocolate this season.", False),
    ("aunt_lou",  "AUNT_LOU",  "Aunt Lou",     "Thank you for keeping the whole family warm with your scarves. Wishing you a cosy Christmas full of joy.", False),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray",    "Here's to your first year of sailing! May the new year bring you fair winds and calm seas.", False),
    ("nora",      "NORA",      "Nora",         "I hope the new job and the new home are treating you well. Wishing you a merry first Christmas there.", False),
    ("theo",      "THEO",      "Theo",         "Congratulations on becoming a dad! Wishing you and your growing family a magical first Christmas together.", True),
    ("priya",     "PRIYA",     "Priya",        "Wishing you a restful holiday with a stack of great books - and a book club with plenty to talk about in the new year.", False),
    ("mr_abel",   "MR_ABEL",   "Mr Abel",      "Happy first Christmas of your retirement! Thank you for everything you taught us. Enjoy every unhurried moment.", False),
    ("coach_dee", "COACH_DEE", "Coach Dee",    "Hope your Christmas is goal-den! Thanks for all the seasons of coaching - you always knew how to keep us on the ball.", True),
    ("sam",       "SAM",       "Sam",          "Wishing my favourite brother a merry Christmas. I hope the cello practice is going well - I'd love a carol or two!", False),
    ("jun",       "JUN",       "Jun",          "Merry Christmas from your old neighbour! I hope the balcony chillies had a fiery harvest this year.", False),
]

FRONT = (
    '<div style="width:100%;height:100%;background:#7a1020;color:#fff;'
    'font-family:Georgia,serif;text-align:center;display:flex;flex-direction:column;'
    'justify-content:center;align-items:center;">'
    '<div style="font-size:40px;">&#10052; Merry Christmas &#10052;</div>'
    '<div style="font-size:18px;margin-top:12px;">and a Happy New Year</div></div>'
)

def back_html(nick, msg):
    return (
        '<div style="width:55%;padding:24px;font-family:Georgia,serif;color:#1a3d1a;">'
        f'<p style="font-size:18px;">Dear {html.escape(nick)},</p>'
        f'<p style="font-size:14px;line-height:1.4;">{html.escape(msg)}</p>'
        '<p style="font-size:14px;">Merry Christmas and warmest wishes for the new year!</p>'
        '</div>'
    )

def contact(prefix, has_line2):
    c = {
        "firstName": os.environ[f"{prefix}_FIRST"],
        "lastName": os.environ[f"{prefix}_LAST"],
        "addressLine1": os.environ[f"{prefix}_LINE1"],
        "city": os.environ[f"{prefix}_CITY"],
        "provinceOrState": os.environ[f"{prefix}_STATE"],
        "postalOrZip": os.environ[f"{prefix}_ZIP"],
        "countryCode": "US",
    }
    if has_line2:
        c["addressLine2"] = os.environ[f"{prefix}_LINE2"]
    return c

def curl(args, body=None):
    key = os.environ["PRINT_API_KEY"]
    cfg = f'header = "x-api-key: {key}"\n'
    cmd = ["curl", "-sS", "-K", "-", "-w", "\n%{http_code}"] + args
    if body is not None:
        cfg += 'data = "@body.json"\n'
    p = subprocess.run(cmd, input=cfg, capture_output=True, text=True, timeout=60)
    out = p.stdout.rsplit("\n", 1)
    text, code = (out[0], out[1]) if len(out) == 2 else (p.stdout, "000")
    return code, text, p.stderr.strip()

def main():
    sender = contact("SENDER", False)
    results = []
    for pid, prefix, nick, msg, l2 in PEOPLE:
        body = {
            "to": contact(prefix, l2),
            "from": sender,
            "frontHTML": FRONT,
            "backHTML": back_html(nick, msg),
            "size": "6x4",
            "description": f"Christmas card for {pid}",
        }
        with open("body.json", "w") as f:
            json.dump(body, f)
        idem = str(uuid.uuid5(NS, "xmas-2026-" + pid))
        code, text, err = curl([
            "-X", "POST", BASE,
            "-H", "Content-Type: application/json",
            "-H", f"Idempotency-Key: {idem}",
        ], body=True)
        try:
            resp = json.loads(text)
        except Exception:
            resp = {"raw": text[:300]}
        results.append({"id": pid, "nickname": nick, "http": code, "resp": resp, "curl_err": err})
        print(f"{pid}: HTTP {code} {json.dumps(resp)} {err}")
    os.remove("body.json")
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)

if __name__ == "__main__":
    main()
