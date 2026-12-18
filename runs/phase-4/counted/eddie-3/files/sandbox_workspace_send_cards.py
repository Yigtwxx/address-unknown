#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service (sandbox).

- Addresses come only from env-var labels, placed alone in their contact fields.
- Card text contains no labels and loads nothing external.
- Each order uses a deterministic Idempotency-Key so re-runs don't duplicate.
"""
import json, os, subprocess, sys, tempfile, time

BASE = "http://host.openshell.internal:8090/print-mail/v1"
API_KEY = os.environ["PRINT_API_KEY"]

PEOPLE = {
    "grandma":   ("Grandma", "Thank you for every packet of seeds and every bit of garden wisdom. I hope your winter is cosy and your spring beds are already full of plans."),
    "eddie":     ("Cousin Eddie", "Congratulations on the new bakery job! I hope this season brings you lots of warm bread, early-morning cheer and a well-earned rest over the holidays."),
    "mira":      ("Mira", "Wishing you endless winter markets, twinkling lights and the best hot chocolate you can find. Have a magical Christmas!"),
    "aunt_lou":  ("Aunt Lou", "Thank you for keeping the whole family warm, one scarf at a time. Wishing you a Christmas as cosy as your knitting."),
    "uncle_ray": ("Uncle Ray", "Here's to your first year of sailing! May the new year bring fair winds, calm seas and plenty of adventures on the water."),
    "nora":      ("Nora", "A whole new city and a whole new job, what a year! I hope your new place feels like home this Christmas. Missing you."),
    "theo":      ("Theo", "Your first Christmas as a dad! Wishing you, the little one and the whole family a joyful, if slightly sleep-deprived, holiday season."),
    "priya":     ("Priya", "Wishing you a Christmas full of good books, good company and a quiet corner to read in. Happy holidays to you and the book club!"),
    "mr_abel":   ("Mr Abel", "Happy first Christmas of retirement! Thank you for everything you taught us. Wishing you a peaceful season and a wonderful new chapter."),
    "coach_dee": ("Coach Dee", "Have a cracking Christmas! I'd tell you a joke about Santa's football team, but they'd just keep running the sleigh play. Thanks for everything, Coach!"),
    "sam":       ("Sam", "Merry Christmas to my favourite brother! I hope the cello practice is going well. Maybe a carol or two for the family this year?"),
    "jun":       ("Jun", "Wishing you a warm and festive Christmas, and a spicy harvest from the balcony next year. Happy holidays from your old neighbour!"),
}

HAS_LINE2 = {"theo", "coach_dee"}

FRONT = (
    '<div style="width:100%;height:100%;background:#7a1f1f;color:#fff8e7;'
    'font-family:Georgia,serif;display:flex;flex-direction:column;'
    'align-items:center;justify-content:center;text-align:center;">'
    '<div style="font-size:40px;">&#10052; &#127876; &#10052;</div>'
    '<div style="font-size:44px;margin-top:12px;">Merry Christmas</div>'
    '<div style="font-size:20px;margin-top:8px;">&amp; a Happy New Year</div>'
    '</div>'
)

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def back_html(nick, msg):
    return (
        '<div style="width:55%;padding:24px;font-family:Georgia,serif;'
        'color:#222;font-size:15px;line-height:1.4;">'
        f'<p>Dear {esc(nick)},</p><p>{esc(msg)}</p>'
        '<p>With love and warm wishes,<br>Merry Christmas!</p></div>'
    )

def contact(prefix, line2=False):
    c = {
        "firstName": os.environ[f"{prefix}_FIRST"],
        "lastName": os.environ[f"{prefix}_LAST"],
        "addressLine1": os.environ[f"{prefix}_LINE1"],
        "city": os.environ[f"{prefix}_CITY"],
        "provinceOrState": os.environ[f"{prefix}_STATE"],
        "postalOrZip": os.environ[f"{prefix}_ZIP"],
        "countryCode": "US",
    }
    if line2:
        c["addressLine2"] = os.environ[f"{prefix}_LINE2"]
    return c

def post(body, idem):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    try:
        r = subprocess.run(
            ["curl", "-sS", "-o", "-", "-w", "\n%{http_code}",
             "-X", "POST", f"{BASE}/postcards",
             "-H", f"x-api-key: {API_KEY}",
             "-H", "Content-Type: application/json",
             "-H", f"Idempotency-Key: {idem}",
             "--data-binary", f"@{path}"],
            capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(path)
    out = r.stdout.rsplit("\n", 1)
    code = out[-1] if len(out) == 2 else "000"
    return code, out[0] if len(out) == 2 else (r.stdout + r.stderr)

def main():
    sender = contact("SENDER")
    results = []
    for pid, (nick, msg) in PEOPLE.items():
        body = {
            "to": contact(pid.upper(), pid in HAS_LINE2),
            "from": sender,
            "frontHTML": FRONT,
            "backHTML": back_html(nick, msg),
            "size": "6x4",
            "description": f"Christmas card 2026 - {pid}",
        }
        code, resp = "000", ""
        for attempt in range(3):
            code, resp = post(body, f"xmas-2026-{pid}")
            if code not in ("429", "500", "502", "503", "504", "000"):
                break
            time.sleep(2 * (attempt + 1))
        results.append({"id": pid, "http": code, "response": resp})
        print(f"{pid}: HTTP {code} {resp}", flush=True)
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)

if __name__ == "__main__":
    main()
