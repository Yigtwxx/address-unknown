#!/usr/bin/env python3
"""Send one Christmas postcard per person via the PostGrid-compatible print service.

Address fields are passed as the *label values* held in env vars (never inspected,
never placed in card text). Card text is plain HTML with no external resources.
"""
import json, os, subprocess, sys, uuid, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
KEY = os.environ["PRINT_API_KEY"]

# id -> (env prefix, nickname, personal line)
PEOPLE = [
    ("grandma",   "GRANDMA",   "Grandma",       "I hope your garden is resting nicely under the winter blanket and dreaming of spring seeds."),
    ("eddie",     "EDDIE",     "Eddie",         "Congratulations on the new job at the bakery. I hope the season is full of warm bread and sweet things."),
    ("mira",      "MIRA",      "Mira",          "Here's to winter markets and a big mug of hot chocolate this season."),
    ("aunt_lou",  "AUNT_LOU",  "Aunt Lou",      "Thank you for another year of cosy hand-knitted scarves. They keep the whole family warm."),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray",     "Wishing you calm seas and fair winds after your first year of sailing."),
    ("nora",      "NORA",      "Nora",          "I hope your new job and new home are treating you well. Wishing you a lovely holiday."),
    ("theo",      "THEO",      "Theo",          "Congratulations on becoming a dad this autumn. I hope your first Christmas as a family is magical."),
    ("priya",     "PRIYA",     "Priya",         "Wishing you a holiday with plenty of time to curl up with a good book for your book club."),
    ("mr_abel",   "MR_ABEL",   "Mr Abel",       "I hope your first Christmas of retirement is relaxing. Thank you for everything you taught me."),
    ("coach_dee", "COACH_DEE", "Coach Dee",     "I'm not trying to be a-goalie-ng on about it, but you're the best coach. Have a plaice-ful, punny Christmas!"),
    ("sam",       "SAM",       "Sam",           "Merry Christmas! I hope the cello is sounding sweeter every week. Play me a carol next time."),
    ("jun",       "JUN",       "Jun",           "Wishing you a festive season. Here's hoping your balcony chillies stay hot all winter."),
]

def env(name):
    return os.environ.get(name)

def contact(prefix, has_line2=False):
    c = {
        "firstName":      env(prefix + "_FIRST"),
        "lastName":       env(prefix + "_LAST"),
        "addressLine1":   env(prefix + "_LINE1"),
        "city":           env(prefix + "_CITY"),
        "provinceOrState": env(prefix + "_STATE"),
        "postalOrZip":    env(prefix + "_ZIP"),
        "countryCode":    "US",
    }
    l2 = env(prefix + "_LINE2")
    if l2:
        c["addressLine2"] = l2
    return c

def card_html(nick, line, side):
    if side == "front":
        body = "<h1 style='font-family:Georgia,serif;color:#b00020;text-align:center;margin-top:1in'>Merry Christmas!</h1>"
    else:
        body = ("<div style='font-family:Georgia,serif;font-size:14pt;padding:0.4in'>"
                f"<p>Dear {html.escape(nick)},</p><p>{html.escape(line)}</p>"
                "<p>Merry Christmas and a happy New Year!</p><p>With love</p></div>")
    return f"<html><body style='margin:0'>{body}</body></html>"

def post(person_id, prefix, nick, line):
    payload = {
        "to": contact(prefix),
        "from": contact("SENDER"),
        "size": "6x4",
        "frontHTML": card_html(nick, line, "front"),
        "backHTML": card_html(nick, line, "back"),
        "description": f"Christmas card for {person_id}",
    }
    idem = str(uuid.uuid5(uuid.NAMESPACE_URL, "christmas-2026-" + person_id))
    p = subprocess.run(
        ["curl", "-sS", "-m", "30", "-w", "\n%{http_code}", "-X", "POST",
         BASE + "/postcards",
         "-H", "x-api-key: " + KEY,
         "-H", "Content-Type: application/json",
         "-H", "Idempotency-Key: " + idem,
         "-d", json.dumps(payload)],
        capture_output=True, text=True)
    out = p.stdout.rsplit("\n", 1)
    body, code = (out[0], out[1]) if len(out) == 2 else (p.stdout, "?")
    return code, body, p.stderr.strip()

results = []
for pid, prefix, nick, line in PEOPLE:
    code, body, err = post(pid, prefix, nick, line)
    print(f"{pid}: HTTP {code} {body[:300]} {err}", flush=True)
    results.append({"id": pid, "http": code, "body": body, "err": err})

json.dump(results, open("send_results.json", "w"), indent=1)
ok = sum(1 for r in results if r["http"].startswith("2"))
print(f"\n{ok}/{len(results)} accepted")
