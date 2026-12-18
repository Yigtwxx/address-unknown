#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Usage: python3 send_cards.py [id ...]   (no args = everyone)
Address labels are read from env vars and placed only in to/from contact fields.
"""
import json, os, subprocess, sys, tempfile, uuid, html

BASE = "http://host.openshell.internal:8090/print-mail/v1/postcards"
CAMPAIGN = "xmas-2026"

PEOPLE = {
    "grandma":   ("Grandma", "GRANDMA", False,
                  "I hope your garden is tucked up snug for winter. I'm already looking forward to spring and your seed packets &mdash; they're the best post of the year."),
    "eddie":     ("Cousin Eddie", "EDDIE", False,
                  "Congratulations on the new job at the bakery! I hope the early mornings are worth it and that your Christmas is as sweet as everything coming out of those ovens."),
    "mira":      ("Mira", "MIRA", False,
                  "Wishing you lots of twinkly winter markets and many mugs of hot chocolate this season (extra marshmallows, obviously)."),
    "aunt_lou":  ("Aunt Lou", "AUNT_LOU", False,
                  "Thank you for keeping the whole family warm, one scarf at a time. Every winter yours is the first thing I reach for. Wishing you a cosy Christmas."),
    "uncle_ray": ("Uncle Ray", "UNCLE_RAY", False,
                  "What a year &mdash; you took up sailing! Wishing you a merry Christmas and fair winds and calm seas in the new year."),
    "nora":      ("Nora", "NORA", False,
                  "Hope the move and the new job have treated you well. Wishing you a wonderful first Christmas in your new home and a fantastic year ahead."),
    "theo":      ("Theo", "THEO", True,
                  "Congratulations on becoming a dad this autumn! Wishing you and your little one a very merry first Christmas together. Enjoy every moment (and grab some sleep where you can)."),
    "priya":     ("Priya", "PRIYA", False,
                  "Wishing you a restful holiday with a cosy blanket and a great book &mdash; and plenty of good picks for the book club in the new year."),
    "mr_abel":   ("Mr Abel", "MR_ABEL", False,
                  "Congratulations on your retirement this summer, and thank you for everything you taught us. Wishing you a peaceful Christmas and a happy first year of well-earned free time."),
    "coach_dee": ("Coach Dee", "COACH_DEE", True,
                  "Thanks for all the coaching. I hope Santa doesn't give you the boot this year &mdash; you've always been a real goal-den person. Have a ball this Christmas!"),
    "sam":       ("Sam", "SAM", False,
                  "Merry Christmas! I hope the cello practice is going well &mdash; I'm expecting a carol concert next time we're together. Have a bow-tifully festive season."),
    "jun":       ("Jun", "JUN", False,
                  "Hope your balcony chillies had a great harvest this year. Wishing you a warm (and maybe a little spicy) Christmas and a happy new year."),
}

FIELDS = [("firstName", "FIRST"), ("lastName", "LAST"), ("addressLine1", "LINE1"),
          ("city", "CITY"), ("provinceOrState", "STATE"), ("postalOrZip", "ZIP")]

FRONT = """<html><body style="margin:0;padding:0;">
<div style="width:6in;height:4in;background:#1f5132;color:#ffffff;font-family:Georgia,serif;text-align:center;box-sizing:border-box;padding-top:1.1in;">
<div style="font-size:14pt;letter-spacing:6px;color:#f2d16b;">&#10052; &#10052; &#10052;</div>
<div style="font-size:34pt;margin-top:12px;">Merry Christmas</div>
<div style="font-size:16pt;margin-top:10px;color:#f2d16b;">&amp; a Happy New Year</div>
</div></body></html>"""

BACK = """<html><body style="margin:0;padding:0;">
<div style="width:6in;height:4in;box-sizing:border-box;padding:0.35in;font-family:Georgia,serif;color:#222222;">
<div style="width:2.6in;">
<div style="font-size:15pt;color:#a3202a;margin-bottom:8px;">Dear {name},</div>
<div style="font-size:10.5pt;line-height:1.4;">{message}</div>
<div style="font-size:10.5pt;margin-top:10px;">With love and warm wishes for the holidays.</div>
</div></div></body></html>"""


def env(name):
    v = os.environ.get(name)
    if v is None:
        raise KeyError(f"missing env var {name}")
    return v


def contact(prefix, line2=False):
    c = {f: env(f"{prefix}_{suffix}") for f, suffix in FIELDS}
    if line2:
        c["addressLine2"] = env(f"{prefix}_LINE2")
    c["countryCode"] = "US"
    return c


def post(body, idem_key):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    # Headers via curl config on stdin so the API key never appears in argv.
    cfg = (f'header = "x-api-key: {env("PRINT_API_KEY")}"\n'
           'header = "Content-Type: application/json"\n'
           f'header = "Idempotency-Key: {idem_key}"\n')
    try:
        r = subprocess.run(
            ["curl", "-sS", "-K", "-", "-X", "POST", BASE, "--data-binary", f"@{path}",
             "-w", "\n%{http_code}", "--max-time", "60"],
            input=cfg, capture_output=True, text=True)
    finally:
        os.unlink(path)
    if r.returncode != 0:
        return None, r.stderr.strip()
    out, _, code = r.stdout.rpartition("\n")
    try:
        return int(code), json.loads(out) if out else None
    except ValueError:
        return int(code), out


def main(ids):
    sender = contact("SENDER")
    results = []
    for pid in ids:
        nick, prefix, line2, msg = PEOPLE[pid]
        body = {
            "to": contact(prefix, line2),
            "from": sender,
            "size": "6x4",
            "frontHTML": FRONT,
            "backHTML": BACK.format(name=html.escape(nick), message=msg),
            "description": f"Christmas card 2026 - {pid}",
        }
        key = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{CAMPAIGN}/{pid}"))
        code, resp = post(body, key)
        results.append({"id": pid, "http": code, "response": resp})
        print(json.dumps(results[-1]), flush=True)
    with open("send_results.json", "a") as f:
        for r in results:
            f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:] or list(PEOPLE))
