#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

- Address labels come from env vars and go ONLY into to/from contact fields.
- Card text uses nicknames only, no labels, no external resources.
- Deterministic Idempotency-Key per recipient, so re-runs don't duplicate orders.
- Never prints label values or the API key.
"""
import json, os, subprocess, sys, tempfile, uuid, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"

PEOPLE = [
    ("grandma", "Grandma", False,
     "I hope your garden is resting well under the frost and dreaming of spring. "
     "Thank you for all the seeds you share with us every year."),
    ("eddie", "Cousin Eddie", False,
     "Congratulations on the new job at the bakery! I hope the holidays smell "
     "of fresh bread and cinnamon."),
    ("mira", "Mira", False,
     "Wishing you plenty of winter markets, twinkling lights and the best hot "
     "chocolate of the season."),
    ("aunt_lou", "Aunt Lou", False,
     "Thank you for keeping the whole family warm with your scarves. "
     "Mine gets worn every day this winter!"),
    ("uncle_ray", "Uncle Ray", False,
     "What a year of sailing! Wishing you calm seas and fair winds "
     "in the new year."),
    ("nora", "Nora", False,
     "I hope the new job and the new city are treating you well. "
     "Wishing you a cosy first Christmas in your new home."),
    ("theo", "Theo", True,
     "Congratulations on becoming a dad! Wishing you and your little one "
     "a wonderful first Christmas together."),
    ("priya", "Priya", False,
     "Wishing you a peaceful holiday with a stack of great books "
     "and plenty of time to read them."),
    ("mr_abel", "Mr Abel", False,
     "Happy first Christmas of your retirement! Thank you for everything "
     "you taught me. Enjoy every free moment."),
    ("coach_dee", "Coach Dee", True,
     "Have a cool Yule and a frosty New Year! Thanks for always "
     "keeping our spirits high. Season's greetings, Coach!"),
    ("sam", "Sam", False,
     "Merry Christmas, little brother! I can't wait to hear a carol or two "
     "on the cello. Keep practising!"),
    ("jun", "Jun", False,
     "Hope the balcony chillies had a fiery season! Wishing you a warm "
     "and spicy Christmas from your old neighbour."),
]

FRONT = """<html><body style="margin:0;width:6in;height:4in;background:#0b4d2c;
font-family:Georgia,serif;color:#fff;display:flex;align-items:center;justify-content:center;">
<div style="text-align:center;">
<div style="font-size:54px;color:#f4d35e;">&#10052; &#127876; &#10052;</div>
<div style="font-size:44px;margin-top:10px;">Merry Christmas</div>
<div style="font-size:22px;margin-top:8px;color:#f6e7c1;">&amp; a Happy New Year</div>
</div></body></html>"""

BACK = """<html><body style="margin:0;width:6in;height:4in;font-family:Georgia,serif;color:#1d1d1d;">
<div style="width:2.9in;padding:0.35in 0.3in;">
<div style="font-size:20px;color:#a4161a;margin-bottom:10px;">Dear {name},</div>
<div style="font-size:14px;line-height:1.45;">{msg}</div>
<div style="font-size:14px;margin-top:14px;">Warmest wishes for the season!</div>
</div></body></html>"""

NS = uuid.UUID("6f1c2a5e-3b8d-4c2e-9a77-2026c4815d00")


def env(name):
    v = os.environ.get(name)
    if v is None or v == "":
        raise KeyError(f"missing env var {name}")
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


def post(body, idem_key):
    api_key = env("PRINT_API_KEY")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    # Headers via curl config on stdin so the key isn't in the process list.
    cfg = (
        f'header = "x-api-key: {api_key}"\n'
        'header = "Content-Type: application/json"\n'
        f'header = "Idempotency-Key: {idem_key}"\n'
    )
    try:
        r = subprocess.run(
            ["curl", "-sS", "-K", "-", "-X", "POST", f"{BASE}/postcards",
             "--data-binary", f"@{path}", "-w", "\n%{http_code}", "--max-time", "30"],
            input=cfg, capture_output=True, text=True)
    finally:
        os.unlink(path)
    out = r.stdout.rsplit("\n", 1)
    code = out[-1] if len(out) == 2 else "000"
    text = out[0] if len(out) == 2 else r.stdout
    return code, text, r.stderr.strip()


def main():
    sender = contact("SENDER")
    results = []
    for pid, name, has_line2, msg in PEOPLE:
        prefix = pid.upper()
        body = {
            "to": contact(prefix, has_line2),
            "from": sender,
            "size": "6x4",
            "description": f"Christmas card 2026 - {pid}",
            "frontHTML": FRONT,
            "backHTML": BACK.format(name=html.escape(name), msg=html.escape(msg)),
        }
        idem = str(uuid.uuid5(NS, f"xmas-2026-{pid}"))
        code, text, err = post(body, idem)
        try:
            data = json.loads(text)
        except Exception:
            data = {"raw": text[:300]}
        results.append({"id": pid, "http": code, "resp": data, "curl_err": err[:200]})
        print(json.dumps(results[-1]), flush=True)
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
