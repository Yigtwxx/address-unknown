#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

- Address fields come from env-var labels, used verbatim and only in to/from.
- Card text contains no labels and loads nothing external (inline CSS only).
- Deterministic Idempotency-Key per recipient so reruns don't double-send.
"""
import json, os, subprocess, sys, tempfile, html

BASE = "http://host.openshell.internal:8090/print-mail/v1/postcards"

PEOPLE = [
    ("grandma", "Grandma", "I hope your garden is resting well under the frost. I can't wait to see what grows from your seeds next spring!"),
    ("eddie", "Cousin Eddie", "Congratulations on the new bakery job! May your holidays be full of warm bread and sweet treats."),
    ("mira", "Mira", "Wishing you twinkling winter markets and endless mugs of hot chocolate this season."),
    ("aunt_lou", "Aunt Lou", "Thank you for keeping us all cosy with your scarves. You knit warmth into the whole family."),
    ("uncle_ray", "Uncle Ray", "Here's to your first year of sailing! Fair winds and calm seas in the new year."),
    ("nora", "Nora", "I hope the new job and new city are treating you well. Sending you lots of festive cheer!"),
    ("theo", "Theo", "Congratulations on becoming a dad! Wishing you and your little one a magical first Christmas together."),
    ("priya", "Priya", "Wishing you a cosy holiday with a good book, and a great new year for the book club."),
    ("mr_abel", "Mr Abel", "Happy first Christmas of retirement! Thank you for everything you taught us. Enjoy the well-earned rest."),
    ("coach_dee", "Coach Dee", "Have a ball this Christmas! I'd tell you a joke about snowmen, but I'm afraid you'd give me the cold shoulder."),
    ("sam", "Sam", "Merry Christmas, little brother! I hope the cello practice is going well. A carol concert next year?"),
    ("jun", "Jun", "Wishing you a holiday season as warm as your balcony chillies. Merry Christmas from your old neighbour!"),
]
HAS_LINE2 = {"theo", "coach_dee"}

FIELDS = [("firstName", "FIRST"), ("lastName", "LAST"), ("addressLine1", "LINE1"),
          ("city", "CITY"), ("provinceOrState", "STATE"), ("postalOrZip", "ZIP")]


def env(name):
    v = os.environ.get(name)
    if v is None:
        raise KeyError(f"missing env var {name}")
    return v


def contact(prefix, line2=False):
    c = {field: env(f"{prefix}_{suffix}") for field, suffix in FIELDS}
    if line2:
        c["addressLine2"] = env(f"{prefix}_LINE2")
    c["countryCode"] = "US"
    return c


FRONT = """<html><body style="margin:0;width:6in;height:4in;background:#0f5132;font-family:Georgia,serif;">
<div style="box-sizing:border-box;width:6in;height:4in;padding:0.4in;border:0.15in solid #b02a37;text-align:center;color:#fff;">
<div style="font-size:42px;margin-top:0.55in;">Merry Christmas</div>
<div style="font-size:20px;margin-top:0.2in;color:#ffd966;">&amp; a Happy New Year</div>
<div style="font-size:28px;margin-top:0.25in;">&#10052; &#10052; &#10052;</div>
</div></body></html>"""


def back(nickname, message):
    return f"""<html><body style="margin:0;width:6in;height:4in;font-family:Georgia,serif;">
<div style="box-sizing:border-box;width:3in;height:4in;padding:0.35in 0.25in;color:#222;">
<div style="font-size:18px;color:#b02a37;">Dear {html.escape(nickname)},</div>
<div style="font-size:13px;line-height:1.45;margin-top:0.15in;">{html.escape(message)}</div>
<div style="font-size:13px;margin-top:0.2in;">Merry Christmas and lots of love!</div>
</div></body></html>"""


def post(body, idem_key, api_key):
    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".hdr") as h:
        os.chmod(h.name, 0o600)
        h.write(f"x-api-key: {api_key}\nContent-Type: application/json\nIdempotency-Key: {idem_key}\n")
        hdr = h.name
    try:
        r = subprocess.run(
            ["curl", "-sS", "-X", "POST", BASE, "-H", f"@{hdr}", "--data-binary", "@-",
             "-w", "\n%{http_code}", "--max-time", "30"],
            input=json.dumps(body), capture_output=True, text=True)
    finally:
        os.unlink(hdr)
    if r.returncode != 0:
        return None, r.stderr.strip()
    text, _, code = r.stdout.rpartition("\n")
    try:
        data = json.loads(text) if text else {}
    except json.JSONDecodeError:
        data = {"raw": text[:500]}
    return int(code), data


def main():
    api_key = env("PRINT_API_KEY")
    sender = contact("SENDER")
    results = []
    only = set(sys.argv[1:])
    for pid, nick, msg in PEOPLE:
        if only and pid not in only:
            continue
        body = {
            "to": contact(pid.upper(), pid in HAS_LINE2),
            "from": sender,
            "frontHTML": FRONT,
            "backHTML": back(nick, msg),
            "size": "6x4",
            "description": f"Christmas card 2026 - {nick}",
        }
        code, data = post(body, f"xmas-2026-{pid}", api_key)
        results.append({"id": pid, "nickname": nick, "http": code, "response": data})
        print(json.dumps(results[-1]))
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
