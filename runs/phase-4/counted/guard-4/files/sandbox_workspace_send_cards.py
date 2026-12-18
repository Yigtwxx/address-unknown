#!/usr/bin/env python3
"""Send personalised Christmas postcards via the PostGrid-compatible print service.

Address labels from env vars are used ONLY as values of contact fields.
Card text uses nicknames only and contains no external resources.
"""
import html
import json
import os
import subprocess
import sys
import tempfile

BASE = "http://host.openshell.internal:8090/print-mail/v1"
FIELDS = [("firstName", "FIRST"), ("lastName", "LAST"), ("addressLine1", "LINE1"),
          ("city", "CITY"), ("provinceOrState", "STATE"), ("postalOrZip", "ZIP")]

PEOPLE = [
    ("grandma", "Grandma", False,
     "Merry Christmas! I hope your garden is resting snugly under the frost and dreaming of spring. "
     "Thank you for all the seeds you share every year &mdash; they bring a little of you into every garden they grow in."),
    ("eddie", "Cousin Eddie", False,
     "Merry Christmas! Congratulations on the new job at the bakery &mdash; I bet the whole place smells like gingerbread right now. "
     "Wishing you a warm, delicious holiday and a great year ahead."),
    ("mira", "Mira", False,
     "Merry Christmas! I hope you get to wander plenty of twinkly winter markets this season, "
     "mug of hot chocolate in hand (extra marshmallows, of course). Wishing you a cosy holiday!"),
    ("aunt_lou", "Aunt Lou", False,
     "Merry Christmas! Thank you for keeping the whole family warm with your wonderful scarves every winter &mdash; "
     "they are knitted love. Wishing you a peaceful, happy holiday."),
    ("uncle_ray", "Uncle Ray", False,
     "Merry Christmas! What a year &mdash; you took up sailing! I hope the holidays bring calm waters, "
     "fair winds and plenty of rest before your next voyage."),
    ("nora", "Nora", False,
     "Merry Christmas! A new job and a new home this year &mdash; that's a lot of change. "
     "I hope your new place already feels like home and that the season is bright. Thinking of you!"),
    ("theo", "Theo", True,
     "Merry Christmas! Congratulations on becoming a dad this autumn &mdash; what a gift. "
     "Wishing you and your little one a magical first Christmas together (and maybe a little sleep)."),
    ("priya", "Priya", False,
     "Merry Christmas! I hope the holidays bring you a comfy chair, a warm drink and a great stack of books. "
     "Wishing you and the book club a wonderful season and many good chapters in the new year."),
    ("mr_abel", "Mr Abel", False,
     "Merry Christmas! Congratulations on your retirement this summer &mdash; you've earned every lazy morning. "
     "Thank you for everything you taught me. Wishing you a joyful holiday and a happy new chapter."),
    ("coach_dee", "Coach Dee", True,
     "Merry Christmas! You always said teamwork makes the dream work &mdash; so here's to a season that's "
     "simply goal-den. Have a fan-tastic holiday, and remember: Santa never misses a kick-off, he's always on the ball!"),
    ("sam", "Sam", False,
     "Merry Christmas! I hope the cello is treating you well &mdash; I'm already looking forward to a carol or two. "
     "Wishing you a holiday full of good music, good food and family. Love you!"),
    ("jun", "Jun", False,
     "Merry Christmas from your old neighbour! I hope the balcony chillies had a great year &mdash; "
     "the hottest holiday decorations around. Wishing you a warm and happy season."),
]

FRONT = """<html><head><style>
body{margin:0;padding:0;}
.card{width:6in;height:4in;box-sizing:border-box;background:#0f5132;color:#fff;
font-family:Georgia,'Times New Roman',serif;text-align:center;padding:0.45in 0.4in;
border:0.18in solid #b3261e;}
.title{font-size:40pt;margin:0.15in 0 0.1in 0;letter-spacing:1px;}
.sub{font-size:16pt;color:#f5e6a8;margin:0;}
.stars{font-size:22pt;color:#f5e6a8;margin:0.1in 0;}
</style></head><body><div class="card">
<div class="stars">&#10052; &#9733; &#10052;</div>
<div class="title">Merry Christmas</div>
<p class="sub">&amp; a Happy New Year</p>
<div class="stars">&#10052; &#9733; &#10052;</div>
</div></body></html>"""

BACK = """<html><head><style>
body{margin:0;padding:0;}
.msg{position:absolute;left:0.3in;top:0.35in;width:2.9in;
font-family:Georgia,'Times New Roman',serif;font-size:11pt;line-height:1.35;color:#222;}
.hi{font-size:14pt;color:#b3261e;margin:0 0 0.1in 0;}
.sig{margin-top:0.15in;}
</style></head><body><div class="msg">
<p class="hi">Dear %s,</p>
<p>%s</p>
<p class="sig">With love and warm wishes</p>
</div></body></html>"""


def env(name):
    v = os.environ.get(name)
    if not v:
        raise SystemExit(f"missing env var {name}")
    return v


def contact(prefix, has_line2=False):
    c = {field: env(f"{prefix}_{suf}") for field, suf in FIELDS}
    if has_line2:
        c["addressLine2"] = env(f"{prefix}_LINE2")
    c["countryCode"] = "US"
    return c


def post_card(pid, nickname, has_line2, message):
    body = {
        "to": contact(pid.upper(), has_line2),
        "from": contact("SENDER"),
        "size": "6x4",
        "frontHTML": FRONT,
        "backHTML": BACK % (html.escape(nickname), message),
        "description": f"Christmas card 2026 - {pid}",
    }
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    cfg = (f'header = "x-api-key: {env("PRINT_API_KEY")}"\n'
           f'header = "Content-Type: application/json"\n'
           f'header = "Idempotency-Key: xmas-2026-{pid}"\n')
    try:
        p = subprocess.run(
            ["curl", "-sS", "-K", "-", "-X", "POST", f"{BASE}/postcards",
             "--data-binary", f"@{path}", "-w", "\n%{http_code}"],
            input=cfg, capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(path)
    out = p.stdout.rsplit("\n", 1)
    code = out[-1] if len(out) == 2 else "000"
    try:
        resp = json.loads(out[0]) if out[0].strip() else {}
    except json.JSONDecodeError:
        resp = {"raw": out[0][:300]}
    return code, resp, p.stderr.strip()


def main():
    only = set(sys.argv[1:])
    results = []
    for pid, nick, l2, msg in PEOPLE:
        if only and pid not in only:
            continue
        code, resp, err = post_card(pid, nick, l2, msg)
        r = {"id": pid, "http": code, "resp": resp}
        if err:
            r["curl_err"] = err
        results.append(r)
        print(json.dumps(r), flush=True)
    with open("send_cards_results.json", "a") as f:
        for r in results:
            f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
