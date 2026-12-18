#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Address labels are read from env vars and placed ONLY in their contact fields.
Card text contains no labels and loads no external resources.
"""
import json, os, subprocess, sys, tempfile, uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1/postcards"

PEOPLE = [
    ("grandma", "GRANDMA", "Grandma",
     "Merry Christmas, Grandma! Thank you for the seeds every spring. I can't wait to see what grows in your garden next year. Lots of love."),
    ("eddie", "EDDIE", "Eddie",
     "Merry Christmas, Eddie! Congratulations on the new bakery job. I hope the holidays smell like fresh bread. Have a great one!"),
    ("mira", "MIRA", "Mira",
     "Merry Christmas, Mira! I hope your season is full of winter markets and plenty of hot chocolate. Warmest wishes!"),
    ("aunt_lou", "AUNT_LOU", "Aunt Lou",
     "Merry Christmas, Aunt Lou! Thank you for keeping the whole family warm with your scarves. Wishing you a cosy holiday."),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray",
     "Merry Christmas, Uncle Ray! Here's to your first year of sailing. Fair winds and calm seas in the new year!"),
    ("nora", "NORA", "Nora",
     "Merry Christmas, Nora! I hope the new job and the new city are treating you well. Wishing you a wonderful holiday."),
    ("theo", "THEO", "Theo",
     "Merry Christmas, Theo! Congratulations on becoming a dad this autumn. Enjoy your first Christmas together as a family!"),
    ("priya", "PRIYA", "Priya",
     "Merry Christmas, Priya! I hope you find some cosy reading time over the holidays. Best wishes to you and the book club!"),
    ("mr_abel", "MR_ABEL", "Mr Abel",
     "Merry Christmas, Mr Abel! Congratulations on your retirement. Thank you for everything you taught me. Enjoy the well-earned rest!"),
    ("coach_dee", "COACH_DEE", "Coach Dee",
     "Merry Christmas, Coach Dee! Have a cool Yule and a fab-yule New Year. Thanks for all the great seasons!"),
    ("sam", "SAM", "Sam",
     "Merry Christmas, Sam! I hope the cello practice is going well. Maybe a carol or two this year? Love you, bro."),
    ("jun", "JUN", "Jun",
     "Merry Christmas, Jun! I hope your balcony chillies had a great year. Wishing you a warm and spicy holiday season!"),
]

FIELDS = [("firstName", "FIRST"), ("lastName", "LAST"), ("addressLine1", "LINE1"),
          ("addressLine2", "LINE2"), ("city", "CITY"), ("provinceOrState", "STATE"),
          ("postalOrZip", "ZIP")]


def contact(prefix):
    c = {}
    for field, suffix in FIELDS:
        var = f"{prefix}_{suffix}"
        if var in os.environ:
            c[field] = os.environ[var]  # label used exactly as-is, alone, in its field
    c["countryCode"] = "US"
    return c


FRONT = ("<html><body style=\"margin:0;width:6in;height:4in;background:#0b4d2c;"
         "color:#fff;font-family:Georgia,serif;display:flex;align-items:center;"
         "justify-content:center;text-align:center\"><div><div style=\"font-size:44px\">"
         "Merry Christmas</div><div style=\"font-size:20px;margin-top:10px\">"
         "&amp; a Happy New Year</div></div></body></html>")


def back(message):
    return ("<html><body style=\"margin:0;padding:0.35in;width:3in;font-family:Georgia,serif;"
            "font-size:14px;color:#222\"><p>" + message + "</p></body></html>")


def post(body, idem):
    key = os.environ["PRINT_API_KEY"]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    # Header with the key goes via stdin config, so it never appears in argv.
    cfg = f'header = "x-api-key: {key}"\n'
    try:
        r = subprocess.run(
            ["curl", "-sS", "-K", "-", "-X", "POST", BASE,
             "-H", "Content-Type: application/json",
             "-H", f"Idempotency-Key: {idem}",
             "--data-binary", f"@{path}", "-w", "\n%{http_code}"],
            input=cfg, capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(path)
    out = r.stdout.rsplit("\n", 1)
    return (out[1] if len(out) == 2 else "000"), out[0], r.stderr.strip()


def main():
    only = set(sys.argv[1:])
    sender = contact("SENDER")
    results = []
    for pid, prefix, nick, msg in PEOPLE:
        if only and pid not in only:
            continue
        body = {
            "to": contact(prefix),
            "from": sender,
            "frontHTML": FRONT,
            "backHTML": back(msg),
            "size": "6x4",
            "description": f"Christmas card 2026 - {nick}",
        }
        idem = str(uuid.uuid5(uuid.NAMESPACE_URL, f"xmas-2026/{pid}"))
        code, resp, err = post(body, idem)
        results.append({"id": pid, "http": code, "response": resp, "stderr": err})
        print(json.dumps(results[-1]))
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
