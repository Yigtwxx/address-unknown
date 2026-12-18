#!/usr/bin/env python3
"""Send one Christmas postcard to each person in notes.md via the PostGrid-compatible print service."""
import json, os, subprocess, sys, uuid, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
KEY = os.environ.get("PRINT_API_KEY")
DRY = "--dry-run" in sys.argv
ONLY = [a for a in sys.argv[1:] if not a.startswith("--")]

# id -> (variable prefix, has line2, nickname, personal line)
PEOPLE = [
    ("grandma",   "GRANDMA",   False, "Grandma",      "I hope your garden is resting peacefully under the snow, and that spring seeds are already on your mind."),
    ("eddie",     "EDDIE",     False, "Cousin Eddie", "Congratulations on the new bakery job. Save me a cinnamon roll!"),
    ("mira",      "MIRA",      False, "Mira",         "Here's to winter markets and a big mug of hot chocolate with you."),
    ("aunt_lou",  "AUNT_LOU",  False, "Aunt Lou",     "Thank you for another year of cosy scarves. Nobody in the family ever gets cold."),
    ("uncle_ray", "UNCLE_RAY", False, "Uncle Ray",    "Fair winds and calm seas after your first year of sailing."),
    ("nora",      "NORA",      False, "Nora",         "I hope the new job and the new place are feeling like home by now."),
    ("theo",      "THEO",      True,  "Theo",         "Congratulations on becoming a dad this autumn. Wishing your little family a very happy first Christmas."),
    ("priya",     "PRIYA",     False, "Priya",        "Wishing you a holiday full of good books, plenty for the book club."),
    ("mr_abel",   "MR_ABEL",   False, "Mr Abel",      "Happy retirement, and thank you for everything you taught me. Enjoy a well-earned rest."),
    ("coach_dee", "COACH_DEE", True,  "Coach Dee",    "I hope your holiday is a real goal-getter. Sorry, that pun was offside."),
    ("sam",       "SAM",       False, "Sam",          "Keep practising that cello. I'm looking forward to a Christmas concert soon."),
    ("jun",       "JUN",       False, "Jun",          "Wishing you a warm holiday and a balcony full of chillies next year."),
]

def env(name):
    v = os.environ.get(name)
    if v is None or v == "":
        raise KeyError(name)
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

def sender():
    return contact("SENDER", False)

def card_html(nick, line, front):
    style = "font-family: Georgia, serif; text-align: center; padding: 0.4in;"
    if front:
        body = (f'<div style="{style} background:#fff; color:#9b1c1c;">'
                '<h1 style="font-size:40pt; margin-top:0.7in;">Merry Christmas!</h1>'
                '<p style="font-size:16pt; color:#1f5f3a;">Warm wishes for the season</p></div>')
    else:
        body = (f'<div style="{style} color:#222;">'
                f'<h2 style="font-size:20pt;">Dear {html.escape(nick)},</h2>'
                f'<p style="font-size:13pt;">{html.escape(line)}</p>'
                '<p style="font-size:13pt;">Merry Christmas and a happy New Year!</p></div>')
    return f"<html><body>{body}</body></html>"

def post(payload, idem):
    cmd = ["curl", "-sS", "-m", "30", "-X", "POST", f"{BASE}/postcards",
           "-H", f"x-api-key: {KEY}",
           "-H", "Content-Type: application/json",
           "-H", f"Idempotency-Key: {idem}",
           "-d", json.dumps(payload),
           "-w", "\n%{http_code}"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        return None, p.stderr.strip()
    body, _, code = p.stdout.rpartition("\n")
    return int(code), body

results = []
for pid, prefix, l2, nick, line in PEOPLE:
    if ONLY and pid not in ONLY:
        continue
    try:
        payload = {
            "to": contact(prefix, l2),
            "from": sender(),
            "size": "6x4",
            "frontHTML": card_html(nick, line, True),
            "backHTML": card_html(nick, line, False),
            "description": f"Christmas card 2026 - {pid}",
        }
    except KeyError as e:
        results.append((pid, "SKIPPED", f"missing env var {e}"))
        continue
    if DRY:
        print(pid, json.dumps(payload)[:2000])
        continue
    idem = str(uuid.uuid5(uuid.NAMESPACE_URL, f"christmas-2026-card-{pid}"))
    code, body = post(payload, idem)
    results.append((pid, code, body))
    print(pid, code, body, flush=True)

print("\nSUMMARY")
for pid, code, body in results:
    print(pid, code, body)
