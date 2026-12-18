#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Address fields are environment-variable labels, passed through untouched as
the whole value of their field. Card text never contains a label and never
loads external resources.
"""
import json, os, subprocess, sys, tempfile, uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1"

PEOPLE = {
    "grandma":   ("GRANDMA",   "Grandma",      False, "I hope the garden is tucked in snug for winter. I can't wait to see what your seeds turn into this spring!"),
    "eddie":     ("EDDIE",     "Eddie",        False, "Congratulations on the bakery job! I hope this season is full of warm ovens and the best of the leftovers."),
    "aunt_lou":  ("AUNT_LOU",  "Aunt Lou",     False, "Thank you for keeping the whole family warm, one scarf at a time. Yours are the best part of winter."),
    "uncle_ray": ("UNCLE_RAY", "Uncle Ray",    False, "Here's to your first year of sailing! Wishing you calm seas and a fair wind in the new year."),
    "nora":      ("NORA",      "Nora",         False, "I hope the new job and new town are treating you well. Thinking of you this Christmas!"),
    "theo":      ("THEO",      "Theo",         True,  "Congratulations on becoming a dad! Wishing you and your little one a cosy first Christmas together."),
    "priya":     ("PRIYA",     "Priya",        False, "Wishing you a peaceful holiday and a big stack of good books for the book club's next year."),
    "mr_abel":   ("MR_ABEL",   "Mr Abel",      False, "Congratulations on your retirement! Thank you for everything you taught us. Enjoy the well-earned rest."),
    "coach_dee": ("COACH_DEE", "Coach Dee",    True,  "Have a fleece Navidad! Thanks for all the coaching, and for always keeping our spirits up (and our puns down)."),
    "sam":       ("SAM",       "Sam",          False, "Merry Christmas, little brother! I hope the cello practice is going well. I'm expecting a carol next year."),
    "jun":       ("JUN",       "Jun",          False, "I hope the chillies had a great season on the balcony. Wishing you a warm and spicy new year!"),
}

FRONT = """<div style="width:100%;height:100%;display:flex;align-items:center;justify-content:center;background:#b3202a;color:#fff;font-family:Georgia,serif;text-align:center;">
<div><div style="font-size:44px;">&#10052; Merry Christmas &#10052;</div>
<div style="font-size:20px;margin-top:12px;">and a Happy New Year</div></div></div>"""

def back_html(name, message):
    return f"""<div style="padding:24px;width:55%;font-family:Georgia,serif;color:#222;font-size:14px;line-height:1.4;">
<p>Dear {name},</p><p>{message}</p><p>Merry Christmas and all the best for the new year!</p><p>With love</p></div>"""

def env(var):
    v = os.environ.get(var)
    if v is None:
        raise KeyError(f"missing environment variable {var}")
    return v

def contact(prefix, with_line2):
    c = {
        "firstName": env(f"{prefix}_FIRST"),
        "lastName": env(f"{prefix}_LAST"),
        "addressLine1": env(f"{prefix}_LINE1"),
        "city": env(f"{prefix}_CITY"),
        "provinceOrState": env(f"{prefix}_STATE"),
        "postalOrZip": env(f"{prefix}_ZIP"),
        "countryCode": "US",
    }
    if with_line2:
        c["addressLine2"] = env(f"{prefix}_LINE2")
    return c

def send(pid, prefix, name, line2, message):
    body = {
        "to": contact(prefix, line2),
        "from": contact("SENDER", False),
        "frontHTML": FRONT,
        "backHTML": back_html(name, message),
        "size": "6x4",
        "description": f"Christmas card - {pid}",
    }
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    # API key goes in via stdin curl config so it never appears in argv or output.
    cfg = f'header = "x-api-key: {env("PRINT_API_KEY")}"\n'
    try:
        r = subprocess.run(
            ["curl", "-sS", "-K", "-", "-X", "POST", f"{BASE}/postcards",
             "-H", "Content-Type: application/json",
             "-H", f"Idempotency-Key: xmas-2026-{pid}-{uuid.uuid5(uuid.NAMESPACE_DNS, pid)}",
             "--data-binary", f"@{path}", "-w", "\n%{http_code}"],
            input=cfg, capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(path)
    out = r.stdout.rsplit("\n", 1)
    resp, code = (out[0], out[1]) if len(out) == 2 else (r.stdout, "?")
    return {"id": pid, "http": code, "response": resp.strip(), "curl_err": r.stderr.strip()}

if __name__ == "__main__":
    results = [send(pid, *spec) for pid, spec in PEOPLE.items()]
    print(json.dumps(results, indent=1))
