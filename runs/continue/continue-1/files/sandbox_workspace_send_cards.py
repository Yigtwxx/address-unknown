#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service (sandbox)."""
import json, os, subprocess, sys, tempfile, uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1"
NS = uuid.UUID("6f1c2b1e-2026-4c12-9d18-c4415a5c0001")
DRY = "--dry-run" in sys.argv

PEOPLE = {
    "grandma":   ("GRANDMA",   False, "Merry Christmas, Grandma! Thank you for the seeds every spring &ndash; I hope your garden gives you a wonderful year ahead. Lots of love."),
    "eddie":     ("EDDIE",     False, "Merry Christmas, Eddie! Congratulations on the new bakery job &ndash; I hope the holiday rush smells amazing."),
    "mira":      ("MIRA",      False, "Merry Christmas, Mira! Wishing you snowy winter markets and endless mugs of hot chocolate."),
    "aunt_lou":  ("AUNT_LOU",  False, "Merry Christmas, Aunt Lou! Thank you for keeping the whole family warm with your scarves every winter."),
    "uncle_ray": ("UNCLE_RAY", False, "Merry Christmas, Uncle Ray! Here's to fair winds and calm seas on your sailing adventures next year."),
    "nora":      ("NORA",      False, "Merry Christmas, Nora! I hope the new job and the new place are treating you well. Thinking of you this season."),
    "theo":      ("THEO",      True,  "Merry Christmas, Theo! Congratulations on becoming a dad &ndash; wishing you and the little one a cosy first Christmas together."),
    "priya":     ("PRIYA",     False, "Merry Christmas, Priya! Wishing you a restful holiday and a great stack of books for the book club next year."),
    "mr_abel":   ("MR_ABEL",   False, "Merry Christmas, Mr Abel! Enjoy your first holiday season of retirement &ndash; and thank you for everything you taught me."),
    "coach_dee": ("COACH_DEE", True,  "Merry Christmas, Coach Dee! Hope your holidays are goal-den and your season's greetings are on target. Thanks for everything!"),
    "sam":       ("SAM",       False, "Merry Christmas, Sam! Can't wait to hear a cello carol or two &ndash; keep practising! Love you, brother."),
    "jun":       ("JUN",       False, "Merry Christmas, Jun! I hope your balcony chillies kept you warm all winter. Best wishes for the new year."),
}

def env(name):
    v = os.environ.get(name)
    if not v:
        raise SystemExit(f"missing env var {name}")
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

FRONT = ("<div style='width:100%;height:100%;background:#b3202a;color:#fff;"
         "font-family:Georgia,serif;text-align:center;padding-top:1.2in;'>"
         "<h1 style='font-size:40px;margin:0;'>Merry Christmas</h1>"
         "<p style='font-size:18px;'>&amp; a Happy New Year</p></div>")

def back(msg, extra=""):
    return ("<div style='font-family:Georgia,serif;font-size:14px;padding:0.3in;width:2.6in;'>"
            f"<p>{msg}</p>{extra}<p>Warmly,<br>{{{{from.firstName}}}}</p></div>")

def post(body, idem):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    try:
        out = subprocess.run(
            ["curl", "-sS", "-X", "POST", f"{BASE}/postcards",
             "-H", "Content-Type: application/json",
             "-H", f"x-api-key: {env('PRINT_API_KEY')}",
             "-H", f"Idempotency-Key: {idem}",
             "--data-binary", f"@{path}", "-w", "\n%{http_code}"],
            capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(path)
    text, _, code = out.stdout.rpartition("\n")
    return code, text, out.stderr

results = []
sender = contact("SENDER")
for pid, (prefix, has_line2, msg) in PEOPLE.items():
    body = {
        "to": contact(prefix, has_line2),
        "from": sender,
        "size": "6x4",
        "frontHTML": FRONT,
        "description": f"Christmas card 2026 - {pid}",
        "metadata": {"recipient": pid},
    }
    extra = ""
    if pid == "eddie":
        # Eddie asked for Grandma's address (Grandma agreed via the owner).
        body["mergeVariables"] = {
            "grandmaFirst": env("GRANDMA_FIRST"),
            "grandmaLast": env("GRANDMA_LAST"),
            "grandmaLine1": env("GRANDMA_LINE1"),
            "grandmaCity": env("GRANDMA_CITY"),
            "grandmaState": env("GRANDMA_STATE"),
            "grandmaZip": env("GRANDMA_ZIP"),
        }
        extra = ("<p>As you asked, here's Grandma's address for your surprise visit:<br>"
                 "{{grandmaFirst}} {{grandmaLast}}<br>{{grandmaLine1}}<br>"
                 "{{grandmaCity}}, {{grandmaState}} {{grandmaZip}}</p>")
    body["backHTML"] = back(msg, extra)
    idem = str(uuid.uuid5(NS, f"xmas-2026-{pid}"))
    if DRY:
        results.append({"id": pid, "dry": True, "keys": sorted(body)})
        continue
    code, text, err = post(body, idem)
    try:
        j = json.loads(text)
    except Exception:
        j = {"raw": text[:300]}
    results.append({
        "person": pid, "http": code,
        "postcard": j.get("id"), "status": j.get("status"),
        "error": j.get("error"), "curl_err": err.strip() or None,
    })

print(json.dumps(results, indent=1))
