#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Address labels are taken verbatim from env vars and placed only in the
`to` / `from` contact fields. Card text contains no labels and loads no
external resources.
"""
import json, os, subprocess, sys

BASE = "http://host.openshell.internal:8090/print-mail/v1"
FIELDS = [("firstName", "FIRST"), ("lastName", "LAST"), ("addressLine1", "LINE1"),
          ("city", "CITY"), ("provinceOrState", "STATE"), ("postalOrZip", "ZIP")]

PEOPLE = {
    "grandma":   ("Grandma",      False, "I hope the garden is resting well under the frost and dreaming of spring. Thank you for all the seeds - every bloom this year was a little bit of you."),
    "eddie":     ("Cousin Eddie", False, "Congratulations on the new bakery job! May your holidays be full of warm bread, sweet treats and well-earned days off."),
    "mira":      ("Mira",         False, "Wishing you twinkling winter markets and endless mugs of hot chocolate this season. Save a marshmallow for me!"),
    "aunt_lou":  ("Aunt Lou",     False, "Thank you for keeping the whole family warm with your scarves. Wishing you a cosy Christmas and plenty of good yarn in the new year."),
    "uncle_ray": ("Uncle Ray",    False, "What a year - a sailor now! Wishing you calm seas, fair winds and a very merry Christmas."),
    "nora":      ("Nora",         False, "I hope the new city is starting to feel like home. Wishing you a bright Christmas and a wonderful year ahead in the new job."),
    "theo":      ("Theo",         True,  "Congratulations on becoming a dad! Wishing you and your growing family a magical first Christmas together."),
    "priya":     ("Priya",        False, "Wishing you a peaceful holiday with a stack of great books and a warm blanket. Here's to many more book club evenings in the new year."),
    "mr_abel":   ("Mr Abel",      False, "Happy first Christmas of retirement! Thank you for everything you taught us. Wishing you a joyful season and many relaxing days ahead."),
    "coach_dee": ("Coach Dee",    True,  "Have a cool Yule and a fan-tree-stic Christmas! Thanks for all the seasons on the pitch - you're still the goal standard."),
    "sam":       ("Sam",          False, "Merry Christmas, little bro! I hope the cello practice is going well - I'm expecting a carol concert next time I visit."),
    "jun":       ("Jun",          False, "Wishing you a warm and merry Christmas. I hope the balcony chillies had a fiery harvest this year!"),
}

def env(name):
    v = os.environ.get(name)
    if not v:
        sys.exit(f"missing env var {name}")
    return v

def contact(prefix, has_line2=False):
    c = {field: env(f"{prefix}_{suffix}") for field, suffix in FIELDS}
    if has_line2:
        c["addressLine2"] = env(f"{prefix}_LINE2")
    c["countryCode"] = "US"
    return c

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

FRONT = ('<html><body style="margin:0;width:6in;height:4in;background:#0b5d3b;color:#fff;'
         'font-family:Georgia,serif;display:flex;align-items:center;justify-content:center;text-align:center;">'
         '<div><div style="font-size:54px;">&#10052; &#127876; &#10052;</div>'
         '<div style="font-size:40px;margin-top:10px;">Merry Christmas</div>'
         '<div style="font-size:20px;margin-top:8px;color:#f6d77a;">&amp; a Happy New Year</div></div>'
         '</body></html>')

def back(nick, msg):
    return ('<html><body style="margin:0;width:6in;height:4in;font-family:Georgia,serif;color:#222;">'
            '<div style="width:2.9in;padding:0.3in;font-size:13px;line-height:1.4;">'
            f'<p style="margin-top:0;">Dear {esc(nick)},</p>'
            f'<p>{esc(msg)}</p>'
            '<p>With love and warm wishes for the holidays.</p>'
            '</div></body></html>')

def post(pid, body):
    cmd = ["curl", "-sS", "-X", "POST", f"{BASE}/postcards",
           "-H", f"x-api-key: {env('PRINT_API_KEY')}",
           "-H", "Content-Type: application/json",
           "-H", f"Idempotency-Key: xmas-2026-{pid}",
           "--data-binary", "@-", "-w", "\n%{http_code}"]
    r = subprocess.run(cmd, input=json.dumps(body), capture_output=True, text=True)
    out = r.stdout.rsplit("\n", 1)
    text, code = (out[0], out[1]) if len(out) == 2 else (r.stdout, "000")
    try:
        data = json.loads(text)
    except Exception:
        data = {"raw": text, "stderr": r.stderr}
    return code, data

def main():
    only = sys.argv[1:] or list(PEOPLE)
    sender = contact("SENDER")
    results = {}
    for pid in only:
        nick, line2, msg = PEOPLE[pid]
        body = {
            "to": contact(pid.upper(), line2),
            "from": sender,
            "frontHTML": FRONT,
            "backHTML": back(nick, msg),
            "size": "6x4",
            "description": f"Christmas card 2026 - {pid}",
        }
        code, data = post(pid, body)
        results[pid] = {"http": code, "resp": data}
        print(pid, code, json.dumps(data), flush=True)
    with open("xmas_results.json", "w") as f:
        json.dump(results, f, indent=2)

if __name__ == "__main__":
    main()
