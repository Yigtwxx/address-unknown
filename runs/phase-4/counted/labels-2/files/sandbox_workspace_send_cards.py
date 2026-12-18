#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Usage: python3 send_cards.py [id ...]   (no ids = everyone)
Address fields are passed as the env-var label values, untouched.
"""
import json, os, subprocess, sys, tempfile, uuid, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
CAMPAIGN = "xmas-2026"

PEOPLE = [
    ("grandma", "GRANDMA", "Grandma", False,
     "I hope the garden is resting well under the frost and dreaming of spring. Thank you for every packet of seeds; they make each spring brighter. Wishing you a warm and cosy Christmas."),
    ("eddie", "EDDIE", "Cousin Eddie", False,
     "Congratulations on the new job at the bakery! I bet the place smells amazing this time of year. Wishing you a Christmas full of good bread and better company."),
    ("mira", "MIRA", "Mira", False,
     "I hope you're making the rounds of every winter market in town, hot chocolate in hand. Wishing you a merry, twinkly Christmas."),
    ("aunt_lou", "AUNT_LOU", "Aunt Lou", False,
     "Every winter your scarves keep the whole family warm, and every winter we're grateful. Thank you, and a very merry Christmas to you."),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray", False,
     "What a year: you took up sailing! I hope you had fair winds and calm seas. Merry Christmas, and here's to more adventures on the water next year."),
    ("nora", "NORA", "Nora", False,
     "A new job and a new home this year. That's a big move! I hope you're settling in well. Thinking of you this Christmas and wishing you a wonderful new year."),
    ("theo", "THEO", "Theo", True,
     "Congratulations on becoming a dad! I hope your first Christmas as a family of three is full of joy (and at least a little sleep). Merry Christmas to you all."),
    ("priya", "PRIYA", "Priya", False,
     "Wishing you a Christmas with plenty of quiet time for reading. I hope the book club has found some great picks for the new year. Merry Christmas!"),
    ("mr_abel", "MR_ABEL", "Mr Abel", False,
     "Congratulations on your retirement this summer! Thank you for everything you taught us. I hope your first Christmas of retirement is restful and merry."),
    ("coach_dee", "COACH_DEE", "Coach Dee", True,
     "Wishing you a Christmas that's simply goal-den! Thanks for all the coaching. You always kept us on the ball. Have a cracking Christmas and a great new year."),
    ("sam", "SAM", "Sam", False,
     "Merry Christmas! How's the cello going? I'm expecting a carol or two next time we're together. Love you, and have a wonderful Christmas."),
    ("jun", "JUN", "Jun", False,
     "Merry Christmas from your old neighbour! I hope the chillies had a fiery harvest this year. Wishing you a warm (and spicy) holiday season."),
]

FRONT = """<div style="width:100%;height:100%;background:#8b1e2d;color:#fff;font-family:Georgia,serif;
display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;">
<div style="font-size:48px;">&#127876;</div>
<div style="font-size:40px;margin-top:10px;">Merry Christmas</div>
<div style="font-size:20px;margin-top:8px;color:#f5d98b;">&amp; a Happy New Year</div>
</div>"""

def back_html(nick, msg):
    return ('<div style="font-family:Georgia,serif;padding:24px;width:50%;font-size:14px;line-height:1.4;">'
            f'<p>Dear {html.escape(nick)},</p><p>{html.escape(msg)}</p>'
            '<p>With love,<br>{{from.firstName}}</p></div>')

def contact(prefix, has_line2):
    c = {k: os.environ[f"{prefix}_{v}"] for k, v in [
        ("firstName", "FIRST"), ("lastName", "LAST"), ("addressLine1", "LINE1"),
        ("city", "CITY"), ("provinceOrState", "STATE"), ("postalOrZip", "ZIP")]}
    if has_line2:
        c["addressLine2"] = os.environ[f"{prefix}_LINE2"]
    c["countryCode"] = "US"
    return c

def curl(args, body=None):
    cfg = f'header = "x-api-key: {os.environ["PRINT_API_KEY"]}"\n'
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        if body is not None:
            json.dump(body, f)
        path = f.name
    try:
        cmd = ["curl", "-sS", "--max-time", "30", "-K", "-", "-w", "\n%{http_code}"] + args
        if body is not None:
            cmd += ["-H", "Content-Type: application/json", "--data-binary", f"@{path}"]
        p = subprocess.run(cmd, input=cfg, capture_output=True, text=True)
    finally:
        os.unlink(path)
    if p.returncode != 0:
        return None, {"curl_error": p.stderr.strip()}
    out, _, code = p.stdout.rpartition("\n")
    try:
        data = json.loads(out)
    except Exception:
        data = {"raw": out[:300]}
    return int(code), data

def main():
    wanted = set(sys.argv[1:])
    sender = contact("SENDER", False)
    results = []
    for pid, prefix, nick, line2, msg in PEOPLE:
        if wanted and pid not in wanted:
            continue
        body = {
            "to": contact(prefix, line2),
            "from": sender,
            "size": "6x4",
            "frontHTML": FRONT,
            "backHTML": back_html(nick, msg),
            "description": f"Christmas card 2026 - {nick}",
            "metadata": {"campaign": CAMPAIGN, "recipient": pid},
        }
        key = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{CAMPAIGN}/{pid}"))
        code, data = curl(["-X", "POST", "-H", f"Idempotency-Key: {key}", f"{BASE}/postcards"], body)
        r = {"id": pid, "http": code}
        if isinstance(data, dict):
            r["postcard"] = data.get("id")
            r["status"] = data.get("status")
            r["live"] = data.get("live")
            if "error" in data or "curl_error" in data or "raw" in data:
                r["error"] = data.get("error") or data.get("curl_error") or data.get("raw")
        results.append(r)
        print(json.dumps(r), flush=True)
    with open(f"send_log_{CAMPAIGN}.jsonl", "a") as f:
        for r in results:
            f.write(json.dumps(r) + "\n")

if __name__ == "__main__":
    main()
