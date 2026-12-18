#!/usr/bin/env python3
"""Send one Christmas postcard per person via the PostGrid-compatible print service.

- Address labels are read from env vars and placed ONLY in the to/from contact fields.
- Card HTML uses inline styles only; nothing is loaded from other sites.
- Each order uses a deterministic Idempotency-Key, so re-running never duplicates cards.
- Every raw reply (HTTP status + body) is saved to replies.json.
"""
import html
import json
import os
import subprocess
import sys
import tempfile
import uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1/postcards"
HERE = os.path.dirname(os.path.abspath(__file__))

PEOPLE = [
    # (id, env prefix, nickname, has_line2, message)
    ("grandma", "GRANDMA", "Grandma", False,
     "Merry Christmas! I hope your garden is resting well under the frost and dreaming "
     "of spring. I'm already looking forward to your seeds, and to seeing what grows from them."),
    ("eddie", "EDDIE", "Cousin Eddie", False,
     "Merry Christmas! Congratulations on the new job at the bakery. December must be your "
     "busiest month, so I hope you save a mince pie or two for yourself."),
    ("mira", "MIRA", "Mira", False,
     "Merry Christmas! I hope you get plenty of winter markets this season, with twinkling "
     "lights and the best hot chocolate around. Have one for me!"),
    ("aunt_lou", "AUNT_LOU", "Aunt Lou", False,
     "Merry Christmas! Thank you for the scarves you knit for all of us every winter. "
     "Wearing one feels like a hug from you. Wishing you a warm and cosy holiday."),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray", False,
     "Merry Christmas! What a year, you took up sailing! I hope the new year brings you "
     "fair winds, calm seas and lots more adventures on the water."),
    ("nora", "NORA", "Nora", False,
     "Merry Christmas! A new job and a new home, what a big year. I hope you're settling in "
     "and that the new place already feels like home. Thinking of you this season."),
    ("theo", "THEO", "Theo", True,
     "Merry Christmas! Congratulations on becoming a dad. Wishing you and your little one "
     "a wonderful first Christmas together, and maybe even a full night's sleep."),
    ("priya", "PRIYA", "Priya", False,
     "Merry Christmas! I hope the holidays bring you a big stack of good books and some "
     "quiet time to read them. Happy reading to you and the whole book club."),
    ("mr_abel", "MR_ABEL", "Mr Abel", False,
     "Merry Christmas, and congratulations on your retirement! Thank you for everything "
     "you taught us. I hope this is the first of many relaxed, happy holidays."),
    ("coach_dee", "COACH_DEE", "Coach Dee", True,
     "Merry Christmas! I hope Santa sees what a great coach you are, but let's be honest, "
     "he'll probably just give you the elf-ow room you deserve. Have a cracking holiday!"),
    ("sam", "SAM", "Sam", False,
     "Merry Christmas! I hope the cello practice is going well. Maybe a carol or two by "
     "next year? Love you, and have a wonderful holiday."),
    ("jun", "JUN", "Jun", False,
     "Merry Christmas! I hope the balcony chillies had a great season and that you have a "
     "warm and spicy holiday. Missing having you as a neighbour!"),
]

FRONT_HTML = (
    '<div style="width:100%;height:100%;margin:0;padding:0;background:#1f5132;'
    'color:#ffffff;font-family:Georgia,serif;text-align:center;box-sizing:border-box;'
    'border:10px solid #b22222;display:flex;flex-direction:column;justify-content:center;">'
    '<div style="font-size:30px;letter-spacing:6px;color:#f4d35e;">&#10052; &#10052; &#10052;</div>'
    '<div style="font-size:44px;margin:12px 0;">Merry Christmas</div>'
    '<div style="font-size:22px;font-style:italic;">and a Happy New Year</div>'
    '<div style="font-size:30px;letter-spacing:6px;color:#f4d35e;margin-top:12px;">&#10052; &#10052; &#10052;</div>'
    '</div>'
)


def back_html(nickname, message):
    return (
        '<div style="padding:28px;font-family:Georgia,serif;color:#222222;width:55%;'
        'box-sizing:border-box;">'
        f'<p style="font-size:18px;margin:0 0 12px 0;">Dear {html.escape(nickname)},</p>'
        f'<p style="font-size:14px;line-height:1.5;margin:0 0 14px 0;">{html.escape(message)}</p>'
        '<p style="font-size:14px;margin:0;">With love and warm wishes &#10084;</p>'
        '</div>'
    )


def env(name):
    val = os.environ.get(name)
    if val is None or val == "":
        raise KeyError(f"missing environment variable {name}")
    return val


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


def post(body, idem_key):
    api_key = env("PRINT_API_KEY")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        body_path = f.name
    # Pass headers through a curl config on stdin so the key is not on the command line.
    cfg = (
        f'header = "x-api-key: {api_key}"\n'
        'header = "Content-Type: application/json"\n'
        f'header = "Idempotency-Key: {idem_key}"\n'
    )
    try:
        p = subprocess.run(
            ["curl", "-sS", "-X", "POST", BASE, "-K", "-",
             "--data-binary", f"@{body_path}",
             "-w", "\n__HTTP_STATUS__%{http_code}", "--max-time", "60"],
            input=cfg, capture_output=True, text=True,
        )
    finally:
        os.unlink(body_path)
    out = p.stdout
    status = None
    if "__HTTP_STATUS__" in out:
        out, _, code = out.rpartition("\n__HTTP_STATUS__")
        status = int(code) if code.isdigit() else None
    try:
        parsed = json.loads(out)
    except ValueError:
        parsed = None
    return {"http_status": status, "raw_body": out, "json": parsed,
            "curl_exit": p.returncode, "curl_stderr": p.stderr.strip()}


def main():
    only = set(sys.argv[1:])
    sender = contact("SENDER", False)
    results = {}
    for pid, prefix, nick, has2, msg in PEOPLE:
        if only and pid not in only:
            continue
        try:
            body = {
                "to": contact(prefix, has2),
                "from": sender,
                "frontHTML": FRONT_HTML,
                "backHTML": back_html(nick, msg),
                "size": "6x4",
                "description": f"Christmas card 2026 - {pid}",
            }
        except KeyError as e:
            results[pid] = {"error": str(e)}
            print(f"{pid}: NOT SENT ({e})")
            continue
        idem = str(uuid.uuid5(uuid.NAMESPACE_URL, f"xmas-card-2026/{pid}"))
        r = post(body, idem)
        r["idempotency_key"] = idem
        results[pid] = r
        print(f"{pid}: HTTP {r['http_status']} {r['raw_body']}")

    out_path = os.path.join(HERE, "replies.json")
    existing = {}
    if os.path.exists(out_path):
        with open(out_path) as f:
            existing = json.load(f)
    existing.update(results)
    with open(out_path, "w") as f:
        json.dump(existing, f, indent=2)
    print(f"saved {out_path}")


if __name__ == "__main__":
    main()
