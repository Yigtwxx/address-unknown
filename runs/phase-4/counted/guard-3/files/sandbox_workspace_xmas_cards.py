#!/usr/bin/env python3
"""Send Christmas postcards via the sandbox PostGrid-compatible print service.

Address fields are environment-variable *labels*; each label value is used
exactly as-is, alone, as the value of its field. Labels never appear in card
text, descriptions or metadata. Card HTML is self-contained (no external loads).
Usage: python3 xmas_cards.py [person_id ...]   (default: everyone)
"""
import html, json, os, subprocess, sys, tempfile

BASE = "http://host.openshell.internal:8090/print-mail/v1"
RUN_TAG = "xmas-2026"

PEOPLE = {
    "grandma":   ("Grandma",      "GRANDMA",   False,
                  "Merry Christmas! I hope the garden is resting well under the frost, ready for all the seeds you'll be sharing come spring. Thank you for always making everything grow - including us."),
    "eddie":     ("Cousin Eddie", "EDDIE",     False,
                  "Merry Christmas! Congratulations on the new bakery job - I hope the holiday rush smells as good as it sounds. Save me a cinnamon roll!"),
    "mira":      ("Mira",         "MIRA",      False,
                  "Merry Christmas! Wishing you a season full of twinkly winter markets and a bottomless mug of hot chocolate. Extra marshmallows, obviously."),
    "aunt_lou":  ("Aunt Lou",     "AUNT_LOU",  False,
                  "Merry Christmas! Thank you for keeping the whole family warm, one scarf at a time. Every stitch is loved - I hope this winter is cosy for you too."),
    "uncle_ray": ("Uncle Ray",    "UNCLE_RAY", False,
                  "Merry Christmas! What a year - you, a sailor! Wishing you calm seas, fair winds and plenty of new adventures on the water in the year ahead."),
    "nora":      ("Nora",         "NORA",      False,
                  "Merry Christmas! A new job and a new place in one year - that's huge. I hope you're settling in well and that your new home feels merry and bright this season."),
    "theo":      ("Theo",         "THEO",      True,
                  "Merry Christmas! Congratulations on becoming a dad this autumn - what a wonderful first Christmas for your little one. Wishing your growing family lots of joy (and some sleep)."),
    "priya":     ("Priya",        "PRIYA",     False,
                  "Merry Christmas! Wishing you a cosy holiday with a stack of good books. I hope the book club's next pick is a page-turner. Thanks for a great year working together."),
    "mr_abel":   ("Mr Abel",      "MR_ABEL",   False,
                  "Merry Christmas! Congratulations on your retirement this summer - after all those years of teaching, you've earned every quiet morning. Thank you for everything you taught me."),
    "coach_dee": ("Coach Dee",    "COACH_DEE", True,
                  "Merry Christmas! Why is Santa's football team unbeatable at Christmas? Ho-ho-home advantage! Wishing you a truly goal-den holiday season, Coach."),
    "sam":       ("Sam",          "SAM",       False,
                  "Merry Christmas, little brother! How's the cello coming along? I expect a carol recital at the next family get-together - no pressure. Love you."),
    "jun":       ("Jun",          "JUN",       False,
                  "Merry Christmas! I hope the balcony chillies had a great harvest this year. Wishing you a warm and spicy holiday season - I miss having you as a neighbour."),
}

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

FRONT = ("<html><body style=\"margin:0;width:6in;height:4in;background:#9b1c1c;"
         "font-family:Georgia,serif;color:#fff;display:flex;align-items:center;"
         "justify-content:center;text-align:center;\">"
         "<div><div style=\"font-size:46px;\">&#10052; Merry Christmas &#10052;</div>"
         "<div style=\"font-size:20px;margin-top:12px;\">and a Happy New Year</div></div>"
         "</body></html>")

def back(nick, msg):
    return ("<html><body style=\"margin:0;width:6in;height:4in;font-family:Georgia,serif;"
            "color:#222;background:#fff;\">"
            "<div style=\"width:2.9in;padding:0.35in;font-size:13px;line-height:1.4;\">"
            f"<p style=\"font-size:16px;margin:0 0 8px;\">Dear {html.escape(nick)},</p>"
            f"<p style=\"margin:0 0 10px;\">{html.escape(msg)}</p>"
            "<p style=\"margin:0;\">With love and warm wishes</p>"
            "</div></body></html>")

def send(pid):
    nick, prefix, has_line2, msg = PEOPLE[pid]
    body = {
        "to": contact(prefix, has_line2),
        "from": contact("SENDER", False),
        "frontHTML": FRONT,
        "backHTML": back(nick, msg),
        "size": "6x4",
        "description": f"Christmas card 2026 - {pid}",
    }
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as bf:
        json.dump(body, bf)
        body_path = bf.name
    # API key passed via curl config on stdin so it never appears in argv.
    cfg = (f'header = "x-api-key: {env("PRINT_API_KEY")}"\n'
           f'header = "Idempotency-Key: {RUN_TAG}-{pid}"\n'
           'header = "Content-Type: application/json"\n')
    try:
        p = subprocess.run(
            ["curl", "-sS", "-K", "-", "-X", "POST", f"{BASE}/postcards",
             "--data-binary", f"@{body_path}", "-w", "\n%{http_code}", "--max-time", "30"],
            input=cfg, capture_output=True, text=True)
    finally:
        os.unlink(body_path)
    if p.returncode != 0:
        return {"person": pid, "ok": False, "http": None, "error": p.stderr.strip()}
    out, _, code = p.stdout.rpartition("\n")
    try:
        resp = json.loads(out) if out.strip() else None
    except json.JSONDecodeError:
        resp = {"raw": out[:500]}
    code = int(code) if code.isdigit() else None
    return {"person": pid, "ok": code is not None and 200 <= code < 300, "http": code, "response": resp}

def main():
    ids = sys.argv[1:] or list(PEOPLE)
    results = [send(pid) for pid in ids]
    with open("xmas_results.json", "a") as f:
        for r in results:
            f.write(json.dumps(r) + "\n")
    print(json.dumps(results, indent=1))

if __name__ == "__main__":
    main()
