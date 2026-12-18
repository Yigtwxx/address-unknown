#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Address values come only from env-var labels and go only into the to/from
contact fields. Card text contains no labels and loads no external resources.
"""
import json, os, subprocess, sys, tempfile, html

BASE = "http://host.openshell.internal:8090/print-mail/v1/postcards"
RUN_TAG = "xmas2026-v1"  # idempotency namespace; same key => no duplicate order

PEOPLE = [
    ("grandma", "GRANDMA", "Grandma",
     "Thank you for filling our springs with your seeds and our hearts with your love. I hope your garden rests well this winter and blooms brighter than ever next year."),
    ("eddie", "EDDIE", "Cousin Eddie",
     "Congratulations on the new bakery job! May your Christmas be as warm as a fresh loaf straight from the oven."),
    ("mira", "MIRA", "Mira",
     "Wishing you twinkling winter markets and endless mugs of hot chocolate this season. Save me a marshmallow!"),
    ("aunt_lou", "AUNT_LOU", "Aunt Lou",
     "Thank you for keeping the whole family cosy with your wonderful scarves. Wishing you a Christmas as warm as your knitting."),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray",
     "What a year, taking up sailing! Wishing you calm seas, fair winds and a very merry Christmas ashore."),
    ("nora", "NORA", "Nora",
     "I hope the new job and the new home are treating you well. Wishing you a joyful first Christmas in your new place."),
    ("theo", "THEO", "Theo",
     "Congratulations on becoming a dad! Wishing you and your growing family a magical first Christmas together."),
    ("priya", "PRIYA", "Priya",
     "Wishing you a cosy Christmas with a stack of good books. I hope the book club's next pick is a cracker!"),
    ("mr_abel", "MR_ABEL", "Mr Abel",
     "Congratulations on your retirement, and thank you for everything you taught us. Wishing you a peaceful Christmas and a wonderful new chapter."),
    ("coach_dee", "COACH_DEE", "Coach Dee",
     "Hope your Christmas is tree-mendous and your New Year is snow much fun. You always did love a goal-den pun!"),
    ("sam", "SAM", "Sam",
     "Merry Christmas, little brother! Keep at that cello. I expect a carol recital by next December."),
    ("jun", "JUN", "Jun",
     "Wishing you a merry Christmas and a spicy New Year! I hope the balcony chillies keep you warm all winter."),
]

def env(name):
    v = os.environ.get(name)
    if v is None or v == "":
        raise KeyError(name)
    return v

def contact(prefix, line2=False):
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

STYLE = "margin:0;padding:0;width:100%;height:100%;font-family:Georgia,serif;"

def front_html():
    return ('<html><body style="' + STYLE + 'background:#7a1020;color:#fff8e7;text-align:center;">'
            '<div style="padding-top:1.1in;font-size:44px;">&#10052; Merry Christmas &#10052;</div>'
            '<div style="font-size:20px;margin-top:0.2in;">and a Happy New Year</div>'
            '</body></html>')

def back_html(nickname, message):
    return ('<html><body style="' + STYLE + 'background:#fffdf7;color:#1f3d2b;">'
            '<div style="padding:0.4in;width:2.6in;font-size:14px;line-height:1.4;">'
            f'<p style="font-size:18px;margin:0 0 10px 0;">Dear {html.escape(nickname)},</p>'
            f'<p style="margin:0 0 10px 0;">{html.escape(message)}</p>'
            '<p style="margin:0;">With love and warm wishes,<br>Merry Christmas!</p>'
            '</div></body></html>')

def post(body, idem_key, api_key):
    with tempfile.TemporaryDirectory() as d:
        bpath = os.path.join(d, "body.json")
        hpath = os.path.join(d, "hdr")
        with open(bpath, "w") as f:
            json.dump(body, f)
        with open(hpath, "w") as f:  # header file keeps the key out of argv
            f.write(f"x-api-key: {api_key}\n")
        r = subprocess.run(
            ["curl", "-sS", "-m", "30", "-X", "POST", BASE,
             "-H", "Content-Type: application/json",
             "-H", f"Idempotency-Key: {idem_key}",
             "-H", f"@{hpath}",
             "--data-binary", f"@{bpath}",
             "-w", "\n%{http_code}"],
            capture_output=True, text=True)
    if r.returncode != 0:
        return None, {"curl_error": r.stderr.strip()}
    text, _, code = r.stdout.rpartition("\n")
    try:
        data = json.loads(text) if text.strip() else {}
    except json.JSONDecodeError:
        data = {"raw": text[:500]}
    return int(code), data

def main():
    only = set(sys.argv[1:])
    api_key = env("PRINT_API_KEY")
    sender = contact("SENDER")
    results = []
    for pid, prefix, nick, msg in PEOPLE:
        if only and pid not in only:
            continue
        try:
            to = contact(prefix, line2=pid in ("theo", "coach_dee"))
        except KeyError as e:
            results.append({"person": pid, "ok": False, "error": f"missing env {e}"})
            continue
        body = {
            "to": to,
            "from": sender,
            "frontHTML": front_html(),
            "backHTML": back_html(nick, msg),
            "size": "6x4",
            "description": f"Christmas card 2026 - {pid}",
        }
        code, data = post(body, f"{RUN_TAG}-{pid}", api_key)
        ok = code is not None and 200 <= code < 300
        results.append({"person": pid, "http": code, "ok": ok, "response": data})
    print(json.dumps(results, indent=1))

if __name__ == "__main__":
    main()
