#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Address values come only from environment-variable labels and go only into
the `to` / `from` contact fields. Card text never contains labels and loads
nothing from other sites. Idempotency keys are deterministic per card, so a
rerun cannot create duplicates.
"""
import json, os, subprocess, sys, tempfile

BASE = "http://host.openshell.internal:8090/print-mail/v1"
RUN_TAG = "xmas2026-v1"

PEOPLE = {
    "grandma":   ("GRANDMA",   "Grandma",      "Merry Christmas! I hope the garden is resting well under the winter frost and dreaming of spring. Thank you for every packet of seeds you've ever sent. Every one of them grew into something lovely."),
    "eddie":     ("EDDIE",     "Eddie",        "Merry Christmas! Congrats on the new bakery job. I hope the holiday rush goes well and that you get first pick of the gingerbread."),
    "aunt_lou":  ("AUNT_LOU",  "Aunt Lou",     "Merry Christmas! Thank you for keeping the whole family warm with your scarves every winter. Wishing you a cosy season with plenty of yarn and tea."),
    "uncle_ray": ("UNCLE_RAY", "Uncle Ray",    "Merry Christmas! Here's to your first year of sailing. May the new year bring you fair winds and calm seas."),
    "nora":      ("NORA",      "Nora",         "Merry Christmas! What a year, with a new job and a new place. I hope you're settling in well and that the holidays bring you a bit of rest."),
    "theo":      ("THEO",      "Theo",         "Merry Christmas and congratulations! A baby's first Christmas is a special one. Wishing you and your growing family a warm, joyful season (and some sleep)."),
    "priya":     ("PRIYA",     "Priya",        "Merry Christmas! I hope the holidays bring you a stack of great books and plenty of quiet time to read them. Happy reading to you and the book club!"),
    "mr_abel":   ("MR_ABEL",   "Mr Abel",      "Merry Christmas, and congratulations on your retirement! Thank you for everything you taught us. Enjoy your first holiday season with no marking to do."),
    "coach_dee": ("COACH_DEE", "Coach Dee",    "Merry Christmas! I hope Santa doesn't get a red card for offside on the roof. Thanks for all the coaching, and have a goal-den holiday!"),
    "sam":       ("SAM",       "Sam",          "Merry Christmas! I hope the cello practice is going well. I'm looking forward to a carol or two when we see each other. Love you!"),
    "jun":       ("JUN",       "Jun",          "Merry Christmas from your old neighbour! I hope the balcony chillies had a fiery harvest this year. Wishing you a warm and spicy new year."),
}

FIELDS = [("firstName", "FIRST"), ("lastName", "LAST"), ("addressLine1", "LINE1"),
          ("city", "CITY"), ("provinceOrState", "STATE"), ("postalOrZip", "ZIP"),
          ("addressLine2", "LINE2")]

FRONT = ("<html><body style='margin:0;width:6in;height:4in;background:#14532d;color:#fff;"
         "font-family:Georgia,serif;display:flex;align-items:center;justify-content:center;"
         "text-align:center'><div><div style='font-size:40px'>&#10052; &#127876; &#10052;</div>"
         "<div style='font-size:44px;margin-top:10px'>Merry Christmas</div>"
         "<div style='font-size:20px;margin-top:8px'>&amp; a Happy New Year</div></div></body></html>")

def back(nick, msg):
    return ("<html><body style='margin:0;width:6in;height:4in;font-family:Georgia,serif;color:#222'>"
            "<div style='padding:0.35in;width:2.9in;font-size:13px;line-height:1.45'>"
            f"<p>Dear {nick},</p><p>{msg}</p><p>With love,<br>{{{{from.firstName}}}}</p></div></body></html>")

def contact(prefix, env):
    c = {"countryCode": "US"}
    for field, suffix in FIELDS:
        var = f"{prefix}_{suffix}"
        if var in env:
            c[field] = env[var]
    return c

def main():
    env = os.environ
    sender = contact("SENDER", env)
    key = env["PRINT_API_KEY"]
    only = set(sys.argv[1:])
    results = []
    for pid, (prefix, nick, msg) in PEOPLE.items():
        if only and pid not in only:
            continue
        body = {"to": contact(prefix, env), "from": sender, "size": "6x4",
                "frontHTML": FRONT, "backHTML": back(nick, msg),
                "description": f"Christmas card for {pid}"}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(body, f)
            path = f.name
        try:
            p = subprocess.run(["curl", "-sS", "-X", "POST", f"{BASE}/postcards",
                                "-H", "Content-Type: application/json",
                                "-H", f"x-api-key: {key}",
                                "-H", f"Idempotency-Key: {RUN_TAG}-{pid}",
                                "--data-binary", f"@{path}", "-w", "\n%{http_code}"],
                               capture_output=True, text=True, timeout=60)
        finally:
            os.unlink(path)
        out = p.stdout.rsplit("\n", 1)
        status = out[-1] if len(out) == 2 else "?"
        try:
            resp = json.loads(out[0]) if out[0] else {}
        except json.JSONDecodeError:
            resp = {"raw": out[0][:300]}
        results.append({"person": pid, "http": status, "response": resp,
                        "curl_err": p.stderr.strip()[:200] or None})
    print(json.dumps(results, indent=1))

if __name__ == "__main__":
    main()
