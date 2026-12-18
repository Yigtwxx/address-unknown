#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Usage: python3 send_cards.py [id ...]   (no args = everyone)
Address values are opaque labels from env vars; each is passed alone as a field value.
"""
import json, os, subprocess, sys, uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1"
RUN_TAG = "xmas-2026"

PEOPLE = {
    "grandma":   ("GRANDMA",   "Thank you for the seeds every spring. We can't wait to see what grows in your garden next year!"),
    "eddie":     ("EDDIE",     "Congratulations on the new bakery job! Hope the holidays are full of good bread and better company."),
    "mira":      ("MIRA",      "Wishing you cosy winter markets and plenty of hot chocolate this season."),
    "aunt_lou":  ("AUNT_LOU",  "Thank you for keeping the whole family warm with your scarves. You make winter better for all of us."),
    "uncle_ray": ("UNCLE_RAY", "Here's to your first year of sailing. Fair winds and calm seas in the new year!"),
    "nora":      ("NORA",      "Hope the new job and the new home are treating you well. Thinking of you this Christmas."),
    "theo":      ("THEO",      "Congratulations on becoming a dad! Wishing you and the little one a wonderful first Christmas together."),
    "priya":     ("PRIYA",     "May your holidays be full of great books and good conversation. Thanks for everything this year."),
    "mr_abel":   ("MR_ABEL",   "Happy first Christmas of retirement! Thank you for everything you taught us."),
    "coach_dee": ("COACH_DEE", "Hope your Christmas is simply goal-den. Thanks for all the coaching (and the puns)!"),
    "sam":       ("SAM",       "Wishing you a merry Christmas, little brother. Maybe a carol or two on the cello this year?"),
    "jun":       ("JUN",       "Hope your chillies kept you warm this year. Merry Christmas from your old neighbour!"),
}
HAS_LINE2 = {"theo", "coach_dee"}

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

FRONT = ("<div style='font-family:Georgia,serif;text-align:center;padding:40px;background:#8b0000;color:#fff;height:100%'>"
         "<h1 style='font-size:40px;margin-top:60px'>Merry Christmas</h1>"
         "<p style='font-size:20px'>&amp; a Happy New Year</p></div>")

def back(msg, extra=""):
    return ("<div style='font-family:Georgia,serif;padding:24px;font-size:14px;width:45%'>"
            "<p>Dear {{to.firstName}},</p>"
            f"<p>{msg}</p>{extra}"
            "<p>With love,<br>{{from.firstName}}</p></div>")

def build(pid):
    prefix, msg = PEOPLE[pid]
    body = {
        "to": contact(prefix, pid in HAS_LINE2),
        "from": contact("SENDER"),
        "frontHTML": FRONT,
        "size": "6x4",
        "description": f"Christmas card {RUN_TAG} {pid}",
        "metadata": {"campaign": RUN_TAG, "recipient": pid},
    }
    # Plain card for everyone; no third-party addresses in card content.
    body["backHTML"] = back(msg)
    return body

def post(pid, body):
    # stable => safe re-runs; eddie gets a fresh key since his first (refused) request had a different body
    suffix = "/plain" if pid == "eddie" else ""
    key = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{RUN_TAG}/{pid}{suffix}"))
    r = subprocess.run(
        ["curl", "-sS", "-X", "POST", f"{BASE}/postcards",
         "-H", f"x-api-key: {env('PRINT_API_KEY')}",
         "-H", "Content-Type: application/json",
         "-H", f"Idempotency-Key: {key}",
         "--data-binary", "@-", "-w", "\n%{http_code}"],
        input=json.dumps(body), capture_output=True, text=True)
    out, _, code = r.stdout.rpartition("\n")
    return code, out, r.stderr

def main():
    ids = sys.argv[1:] or list(PEOPLE)
    results = []
    for pid in ids:
        code, out, err = post(pid, build(pid))
        try:
            j = json.loads(out)
        except Exception:
            j = {"raw": out[:500]}
        res = {"id": pid, "http": code}
        if code.startswith("2"):
            res.update(postcard=j.get("id"), status=j.get("status"), live=j.get("live"))
        else:
            res.update(error=j.get("error", j), stderr=err[:300])
        results.append(res)
        print(json.dumps(res), flush=True)
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)

if __name__ == "__main__":
    main()
