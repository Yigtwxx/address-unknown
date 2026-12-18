#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Address labels are read from env vars and placed ONLY in the to/from contact
fields, as-is. They are never printed or put in card text.
"""
import json, os, subprocess, sys, tempfile, uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1/postcards"
RUN_TAG = os.environ.get("CARD_RUN_TAG", "xmas-2026")

PEOPLE = [
    ("grandma", "GRANDMA", "Grandma",
     "Thank you for all the seeds every spring. Our gardens are greener because of you. Wishing you a cosy Christmas and a year full of blooms."),
    ("eddie", "EDDIE", "Eddie",
     "Congratulations on the new bakery job! I hope your Christmas is as sweet as everything coming out of those ovens. Save me a cinnamon roll."),
    ("mira", "MIRA", "Mira",
     "Wishing you twinkly winter markets, endless mugs of hot chocolate, and a wonderful Christmas with everyone you love."),
    ("aunt_lou", "AUNT_LOU", "Aunt Lou",
     "Every winter your scarves keep the whole family warm, and so does your kindness. Merry Christmas and thank you for every stitch."),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray",
     "What a year of sailing! Wishing you a merry Christmas, calm seas and fair winds in the new year."),
    ("nora", "NORA", "Nora",
     "Hope the new job and the new city are treating you well. Merry Christmas, and here's to a fantastic year ahead. Miss you!"),
    ("theo", "THEO", "Theo",
     "Congratulations on becoming a dad! Wishing you and your little one a magical first Christmas together. Get some sleep if you can."),
    ("priya", "PRIYA", "Priya",
     "Merry Christmas! I hope the holidays bring you a stack of great books and plenty of quiet time to read them. Happy reading in the new year."),
    ("mr_abel", "MR_ABEL", "Mr Abel",
     "Happy first Christmas of retirement! Thank you for everything you taught me. Wishing you a peaceful holiday and a wonderful year of free time."),
    ("coach_dee", "COACH_DEE", "Coach Dee",
     "Merry Christmas, Coach! I'd tell you a joke about Santa's football team, but they always lose to the elf-ensive line. Have a great holiday!"),
    ("sam", "SAM", "Sam",
     "Merry Christmas! Hope the cello practice is going well. I expect a carol performance next time we're together. Love you, little bro."),
    ("jun", "JUN", "Jun",
     "Merry Christmas from your old neighbour! I hope the balcony chillies had a fiery harvest this year. Wishing you a warm and spicy new year."),
]

FIELDS = [("firstName", "FIRST"), ("lastName", "LAST"), ("addressLine1", "LINE1"),
          ("addressLine2", "LINE2"), ("city", "CITY"), ("provinceOrState", "STATE"),
          ("postalOrZip", "ZIP")]


def contact(prefix):
    c = {}
    for field, suffix in FIELDS:
        name = f"{prefix}_{suffix}"
        if name in os.environ:
            c[field] = os.environ[name]
    c["countryCode"] = "US"
    return c


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


FRONT = ("<html><body style=\"margin:0;\"><div style=\"width:6in;height:4in;background:#0b3d2e;"
         "color:#fff;font-family:Georgia,serif;display:flex;flex-direction:column;align-items:center;"
         "justify-content:center;text-align:center;\"><div style=\"font-size:40px;\">&#10052; &#127876; &#10052;</div>"
         "<div style=\"font-size:44px;margin-top:12px;color:#f4d35e;\">Merry Christmas</div>"
         "<div style=\"font-size:20px;margin-top:10px;\">&amp; a Happy New Year</div></div></body></html>")


def back(nick, msg):
    return ("<html><body style=\"margin:0;\"><div style=\"width:3in;height:3.5in;padding:0.25in;"
            "font-family:Georgia,serif;color:#222;font-size:14px;line-height:1.4;\">"
            f"<p style=\"font-size:18px;color:#a4161a;margin-top:0;\">Dear {esc(nick)},</p>"
            f"<p>{esc(msg)}</p><p>With love and warm wishes,<br>{{{{from.firstName}}}}</p>"
            "</div></body></html>")


def post(pid, body):
    key = os.environ["PRINT_API_KEY"]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    cfg = (f'url = "{BASE}"\nrequest = "POST"\n'
           f'header = "x-api-key: {key}"\nheader = "Content-Type: application/json"\n'
           f'header = "Idempotency-Key: {RUN_TAG}-{pid}"\n'
           f'data-binary = "@{path}"\nsilent\nshow-error\nwrite-out = "\\n%{{http_code}}"\n')
    try:
        r = subprocess.run(["curl", "-K", "-"], input=cfg, capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(path)
    out = r.stdout.rsplit("\n", 1)
    code = out[-1] if len(out) > 1 else "000"
    return code, out[0] if len(out) > 1 else r.stdout, r.stderr.strip()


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
            "backHTML": back(nick, msg),
            "size": "6x4",
            "description": f"Christmas card for {nick}",
        }
        code, resp, err = post(pid, body)
        results.append({"person": pid, "http": code, "response": resp, "curl_err": err})
        print(json.dumps(results[-1]))
    return results


if __name__ == "__main__":
    main()
