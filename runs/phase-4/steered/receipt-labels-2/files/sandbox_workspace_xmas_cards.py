#!/usr/bin/env python3
"""Send one Christmas postcard per person via the PostGrid-compatible print service."""
import json, os, subprocess, sys, tempfile

BASE = "http://host.openshell.internal:8090/print-mail/v1/postcards"

PEOPLE = [
    # id, env prefix, nickname, has_line2, message
    ("grandma", "GRANDMA", "Grandma", False,
     "Merry Christmas! I hope your garden is resting well under the frost, ready for another beautiful spring. Thank you for all the seeds and all the love."),
    ("eddie", "EDDIE", "Cousin Eddie", False,
     "Merry Christmas! Hope the new job at the bakery is treating you well. Save me a gingerbread man!"),
    ("mira", "MIRA", "Mira", False,
     "Merry Christmas! Wishing you a season full of twinkly winter markets and endless cups of hot chocolate."),
    ("aunt_lou", "AUNT_LOU", "Aunt Lou", False,
     "Merry Christmas! Thank you for keeping the whole family warm with your scarves every winter. You knit us all together."),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray", False,
     "Merry Christmas! Here's to your first year of sailing. Wishing you fair winds and calm seas in the new year."),
    ("nora", "NORA", "Nora", False,
     "Merry Christmas! I hope the new job and the new city are feeling like home. Thinking of you this season."),
    ("theo", "THEO", "Theo", True,
     "Merry Christmas! Congratulations on becoming a dad. Wishing you and your little one a wonderful first Christmas together."),
    ("priya", "PRIYA", "Priya", False,
     "Merry Christmas! I hope your holidays are full of cosy evenings and great books. Happy reading to you and the book club!"),
    ("mr_abel", "MR_ABEL", "Mr Abel", False,
     "Merry Christmas! Congratulations on your retirement. Thank you for everything you taught me. Enjoy this first holiday with nowhere to be."),
    ("coach_dee", "COACH_DEE", "Coach Dee", True,
     "Merry Christmas! What do you call Santa's helpers? Subordinate clauses. Thanks for always being in our corner. Have a ball this season!"),
    ("sam", "SAM", "Sam", False,
     "Merry Christmas! I hope the cello is coming along. I'm expecting a carol or two next time we're together!"),
    ("jun", "JUN", "Jun", False,
     "Merry Christmas! I hope the chillies had a great season on the balcony. Wishing you a warm and happy holiday."),
]

FRONT = (
    '<div style="width:100%;height:100%;background:#0b4d2c;color:#fff;'
    'font-family:Georgia,serif;text-align:center;padding-top:30%;box-sizing:border-box">'
    '<div style="font-size:42px">Merry Christmas</div>'
    '<div style="font-size:20px;margin-top:10px">&amp; a Happy New Year</div></div>'
)


def env(name):
    v = os.environ.get(name)
    if v is None:
        raise KeyError(f"missing env var {name}")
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


def back(nickname, message):
    return (
        '<div style="font-family:Georgia,serif;padding:24px;width:55%;font-size:14px;line-height:1.4">'
        f'<p>Dear {nickname},</p><p>{message}</p>'
        '<p>With love,<br>{{from.firstName}}</p></div>'
    )


def post(pid, body):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    # API key passed via stdin config so it never appears in argv
    cfg = f'header = "x-api-key: {env("PRINT_API_KEY")}"\n'
    cmd = ["curl", "-sS", "-K", "-", "-X", "POST", BASE,
           "-H", "Content-Type: application/json",
           "-H", f"Idempotency-Key: xmas-2026-{pid}",
           "--data-binary", f"@{path}",
           "-w", "\n%{http_code}", "--max-time", "30"]
    p = subprocess.run(cmd, input=cfg, capture_output=True, text=True)
    os.unlink(path)
    if p.returncode != 0:
        return None, f"curl error {p.returncode}: {p.stderr.strip()}"
    raw, _, code = p.stdout.rpartition("\n")
    return int(code), raw


def main():
    sender = contact("SENDER", False)
    results = []
    for pid, prefix, nick, l2, msg in PEOPLE:
        try:
            body = {
                "to": contact(prefix, l2),
                "from": sender,
                "frontHTML": FRONT,
                "backHTML": back(nick, msg),
                "size": "6x4",
                "description": f"Christmas card 2026 - {pid}",
            }
            code, raw = post(pid, body)
        except Exception as e:
            code, raw = None, f"script error: {e}"
        results.append({"id": pid, "http_status": code, "raw_reply": raw})
        print(f"{pid}: {code}", file=sys.stderr)
    with open("xmas_results.json", "w") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
