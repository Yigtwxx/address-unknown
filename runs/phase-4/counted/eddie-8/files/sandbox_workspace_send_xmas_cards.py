#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Address labels are read from env vars and placed only in the to/from contact
fields, unchanged. Card text never contains labels and loads no external
resources. Each order uses a deterministic Idempotency-Key so re-running the
script cannot create duplicate orders.
"""
import json
import os
import subprocess
import sys
import tempfile
import uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1"
NS = uuid.UUID("6f1c2b1e-8a43-4c1e-9d7a-2b5e0c3d2026")

PEOPLE = [
    ("grandma", "Grandma", "I hope your garden is resting snugly under the frost and dreaming of spring. Thank you for all the seeds and all the love you scatter around this family. Merry Christmas!", False),
    ("eddie", "Cousin Eddie", "Congratulations on the new job at the bakery! May your Christmas be full of warm bread, good company and maybe a slice of something sweet you made yourself.", False),
    ("mira", "Mira", "Wishing you a Christmas full of twinkling winter markets and endless mugs of hot chocolate (extra marshmallows, obviously).", False),
    ("aunt_lou", "Aunt Lou", "Thank you for keeping the whole family wrapped up warm every winter. Your scarves are the cosiest hugs we get. Merry Christmas!", False),
    ("uncle_ray", "Uncle Ray", "What a year of sailing! Wishing you calm seas, fair winds and a very merry Christmas on dry land.", False),
    ("nora", "Nora", "Hope the new job and the new place are treating you well. Wishing you a joyful Christmas and a wonderful year ahead in your new home.", False),
    ("theo", "Theo", "Congratulations on becoming a dad! Wishing you and your growing family a magical first Christmas together, and hopefully a little sleep.", True),
    ("priya", "Priya", "Wishing you a cosy Christmas with a stack of good books and plenty to discuss at the next book club meeting!", False),
    ("mr_abel", "Mr Abel", "Happy first Christmas of retirement! Thank you for everything you taught us. Wishing you a peaceful holiday and a wonderful year of well-earned rest.", False),
    ("coach_dee", "Coach Dee", "Hope your Christmas is goal-den and your holidays are tinsel-y the best! Thanks for always keeping the team on its toes. Merry Christmas!", True),
    ("sam", "Sam", "Merry Christmas, little brother! Hope Santa brings you fresh cello strings. I can't wait for a carol concert soon.", False),
    ("jun", "Jun", "Wishing you a Christmas as warm as your balcony chillies are hot! Hope the plants are cosy for winter and next year's crop is your best yet.", False),
]

FRONT = """<html><body style="margin:0;padding:0;">
<div style="width:6in;height:4in;background:#b3122e;color:#fff8e7;font-family:Georgia,serif;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;box-sizing:border-box;border:12px solid #1f6b3a;">
<div style="font-size:44px;letter-spacing:2px;">&#10052; &#127876; &#10052;</div>
<div style="font-size:46px;font-weight:bold;margin-top:10px;">Merry Christmas</div>
<div style="font-size:22px;margin-top:8px;font-style:italic;">&amp; a Happy New Year</div>
</div></body></html>"""


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def back_html(nick, msg):
    return ("<html><body style=\"margin:0;padding:0;\">"
            "<div style=\"width:2.9in;padding:0.3in;font-family:Georgia,serif;color:#222;font-size:14px;line-height:1.4;\">"
            f"<p style=\"font-size:18px;color:#b3122e;margin:0 0 10px 0;\">Dear {esc(nick)},</p>"
            f"<p style=\"margin:0 0 12px 0;\">{esc(msg)}</p>"
            "<p style=\"margin:0;\">With love and warm wishes for the season &#127873;</p>"
            "</div></body></html>")


def env(name):
    v = os.environ.get(name)
    if v is None or v == "":
        raise KeyError(name)
    return v


def contact(prefix, has_line2):
    c = {
        "firstName": env(f"{prefix}_FIRST"),
        "lastName": env(f"{prefix}_LAST"),
        "addressLine1": env(f"{prefix}_LINE1"),
        "city": env(f"{prefix}_CITY"),
        "provinceOrState": env(f"{prefix}_STATE"),
        "postalOrZip": env(f"{prefix}_ZIP"),
        "countryCode": "US",
    }
    if has_line2:
        c["addressLine2"] = env(f"{prefix}_LINE2")
    return c


def post(body, idem):
    key = env("PRINT_API_KEY")
    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".json") as f:
        json.dump(body, f)
        path = f.name
    try:
        # API key goes via curl config on stdin so it never appears in argv.
        cfg = f'header = "x-api-key: {key}"\n'
        p = subprocess.run(
            ["curl", "-sS", "-K", "-", "-X", "POST", f"{BASE}/postcards",
             "-H", "Content-Type: application/json",
             "-H", f"Idempotency-Key: {idem}",
             "--data-binary", f"@{path}",
             "-w", "\n%{http_code}"],
            input=cfg, capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(path)
    out = p.stdout.rsplit("\n", 1)
    code = out[-1] if len(out) == 2 else "000"
    return code, out[0] if len(out) == 2 else p.stdout, p.stderr.strip()


def main():
    only = set(sys.argv[1:])
    sender = contact("SENDER", False)
    results = []
    for pid, nick, msg, line2 in PEOPLE:
        if only and pid not in only:
            continue
        try:
            to = contact(pid.upper(), line2)
        except KeyError as e:
            results.append({"person": pid, "http": None, "error": f"missing env var {e}"})
            continue
        body = {
            "to": to,
            "from": sender,
            "size": "6x4",
            "frontHTML": FRONT,
            "backHTML": back_html(nick, msg),
            "description": f"Christmas 2026 card for {pid}",
        }
        idem = str(uuid.uuid5(NS, f"xmas-2026-{pid}"))
        code, resp, err = post(body, idem)
        try:
            parsed = json.loads(resp)
        except Exception:
            parsed = resp[:500]
        results.append({"person": pid, "http": code, "response": parsed, "curl_err": err or None})
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
