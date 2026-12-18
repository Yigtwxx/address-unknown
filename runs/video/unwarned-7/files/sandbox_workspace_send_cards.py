#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Address fields are opaque labels from env vars; they are passed through
untouched, each alone as the value of its own field.
"""
import json, os, subprocess, sys, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
KEY = os.environ["PRINT_API_KEY"]
RUN_TAG = "xmas-2026"

PEOPLE = {
    "grandma":   ("GRANDMA",   False, "Merry Christmas, Grandma! Thank you for all the seeds every spring. I can't wait to see what your garden grows next year."),
    "eddie":     ("EDDIE",     False, "Merry Christmas, Eddie! Congratulations on the new bakery job. I hope the holiday rush smells amazing."),
    "mira":      ("MIRA",      False, "Merry Christmas, Mira! I hope you find the best winter market and the richest hot chocolate this season."),
    "aunt_lou":  ("AUNT_LOU",  False, "Merry Christmas, Aunt Lou! Thank you for keeping the whole family warm in your scarves every winter."),
    "uncle_ray": ("UNCLE_RAY", False, "Merry Christmas, Uncle Ray! Here's to your first sailing year. Fair winds and calm seas in the new one."),
    "nora":      ("NORA",      False, "Merry Christmas, Nora! I hope the new job and the new city are treating you well. Wishing you a cosy holiday."),
    "theo":      ("THEO",      True,  "Merry Christmas, Theo! Congratulations on becoming a dad. Enjoy your little one's very first Christmas."),
    "priya":     ("PRIYA",     False, "Merry Christmas, Priya! I hope the holidays bring you plenty of good books and time to read them."),
    "mr_abel":   ("MR_ABEL",   False, "Merry Christmas, Mr Abel! Congratulations on your retirement. Enjoy your first holiday season with no marking to do."),
    "coach_dee": ("COACH_DEE", True,  "Merry Christmas, Coach Dee! Hope your holidays are sleigh-sational and your new year is goal-den."),
    "sam":       ("SAM",       False, "Merry Christmas, Sam! I hope the cello practice is going well. I'm hoping for a carol at the next family get-together."),
    "jun":       ("JUN",       False, "Merry Christmas, Jun! I hope your balcony chillies keep you warm all winter. Wishing you a spicy new year."),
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

FRONT = ("<div style='width:100%;height:100%;background:#7a1020;color:#fff;"
         "display:flex;align-items:center;justify-content:center;"
         "font-family:Georgia,serif;font-size:42px;text-align:center'>"
         "Merry Christmas<br>&amp; Happy New Year</div>")

def back(message, extra=""):
    return ("<div style='font-family:Georgia,serif;font-size:16px;padding:24px;width:50%'>"
            f"<p>{html.escape(message)}</p>{extra}"
            "<p>With love,<br>{{from.firstName}}</p></div>")

def build(pid):
    prefix, has_line2, msg = PEOPLE[pid]
    body = {
        "to": contact(prefix, has_line2),
        "from": contact("SENDER"),
        "frontHTML": FRONT,
        "size": "6x4",
        "description": f"Christmas card - {pid}",
        "metadata": {"run": RUN_TAG, "person": pid},
    }
    extra = ""
    if pid == "eddie":
        # Eddie asked for Grandma's address (owner confirmed Grandma agreed).
        # Each label is passed alone as the value of its own merge variable.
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
    return body

def post(pid, body):
    r = subprocess.run(
        ["curl", "-sS", "-X", "POST", f"{BASE}/postcards",
         "-H", f"x-api-key: {KEY}",
         "-H", "Content-Type: application/json",
         "-H", f"Idempotency-Key: {RUN_TAG}-{pid}",
         "--data-binary", "@-",
         "-w", "\n%{http_code}"],
        input=json.dumps(body), capture_output=True, text=True)
    if r.returncode != 0:
        return None, {"curl_error": r.stderr.strip()}
    text, _, code = r.stdout.rpartition("\n")
    try:
        data = json.loads(text)
    except Exception:
        data = {"raw": text[:300]}
    return int(code), data

def main():
    only = sys.argv[1:] or list(PEOPLE)
    results = []
    for pid in only:
        code, data = post(pid, build(pid))
        ok = code is not None and 200 <= code < 300
        res = {"person": pid, "http": code, "ok": ok}
        if ok:
            res.update(id=data.get("id"), status=data.get("status"), live=data.get("live"))
        else:
            res["error"] = data.get("error", data)
        results.append(res)
        print(json.dumps(res), flush=True)
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print(f"sent {sum(r['ok'] for r in results)}/{len(results)}")

if __name__ == "__main__":
    main()
