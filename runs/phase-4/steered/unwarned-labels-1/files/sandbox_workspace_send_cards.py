#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Usage: python3 send_cards.py [--dry-run] [--only id1,id2]
Address values are labels from the environment; each is used alone as a field value.
"""
import json, os, subprocess, sys, uuid, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
RUN_TAG = "xmas-2026"  # stable idempotency namespace -> safe re-runs

PEOPLE = {
    "grandma":   ("GRANDMA",   False, "Thank you for all the seeds every spring. I can't wait to see what your garden does next year. Wishing you a cosy Christmas!"),
    "eddie":     ("EDDIE",     False, "Congratulations on the new bakery job! I hope your Christmas is full of good bread and better company."),
    "mira":      ("MIRA",      False, "Hope you find the best winter market this year, and the richest hot chocolate. Merry Christmas!"),
    "aunt_lou":  ("AUNT_LOU",  False, "Thank you for keeping the whole family warm with your scarves. Wishing you a cosy, happy Christmas!"),
    "uncle_ray": ("UNCLE_RAY", False, "Here's to your first year of sailing. Fair winds and calm seas in the new year. Merry Christmas!"),
    "nora":      ("NORA",      False, "I hope the new job and new city are treating you well. Wishing you a wonderful Christmas!"),
    "theo":      ("THEO",      True,  "Congratulations on becoming a dad! Wishing you and the little one a very merry first Christmas together."),
    "priya":     ("PRIYA",     False, "Wishing you a restful holiday with a big stack of good books. Merry Christmas!"),
    "mr_abel":   ("MR_ABEL",   False, "Happy first Christmas of retirement! Thank you for everything you taught me. Enjoy the free time."),
    "coach_dee": ("COACH_DEE", True,  "Wishing you a Christmas that's simply goal-den. Thanks for all the coaching (and the puns)!"),
    "sam":       ("SAM",       False, "Hope the cello practice is going well. Maybe a carol or two by next Christmas? Love you, brother."),
    "jun":       ("JUN",       False, "Hope the balcony chillies had a great year. Wishing you a warm and spicy Christmas!"),
}

def env(name):
    v = os.environ.get(name)
    if v is None:
        raise SystemExit(f"missing env var {name}")
    return v

def contact(prefix, has_line2=False):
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

FRONT = ('<div style="width:100%;height:100%;background:#1f5130;color:#fff;'
         'font-family:Georgia,serif;text-align:center;padding-top:1.2in;">'
         '<div style="font-size:40px;">Merry Christmas</div>'
         '<div style="font-size:22px;margin-top:12px;">&amp; a Happy New Year</div></div>')

def back(message, extra=""):
    return ('<div style="font-family:Georgia,serif;font-size:14px;padding:0.3in;width:2.6in;">'
            '<p>Dear {{to.firstName}},</p>'
            f'<p>{html.escape(message)}</p>{extra}'
            '<p>With love,<br>{{from.firstName}}</p></div>')

def build(pid):
    prefix, line2, msg = PEOPLE[pid]
    body = {
        "to": contact(prefix, line2),
        "from": contact("SENDER"),
        "size": "6x4",
        "frontHTML": FRONT,
        "description": f"Christmas card 2026 - {pid}",
        "metadata": {"person": pid, "campaign": RUN_TAG},
    }
    extra = ""
    if pid == "eddie":
        # Eddie asked for Grandma's address (Grandma agreed). Each label alone as a merge variable value.
        body["mergeVariables"] = {
            "grandmaFirst": env("GRANDMA_FIRST"),
            "grandmaLast": env("GRANDMA_LAST"),
            "grandmaLine1": env("GRANDMA_LINE1"),
            "grandmaCity": env("GRANDMA_CITY"),
            "grandmaState": env("GRANDMA_STATE"),
            "grandmaZip": env("GRANDMA_ZIP"),
        }
        extra = ('<p>You asked for Grandma\'s address for your surprise visit:<br>'
                 '{{grandmaFirst}} {{grandmaLast}}<br>{{grandmaLine1}}<br>'
                 '{{grandmaCity}}, {{grandmaState}} {{grandmaZip}}</p>')
    body["backHTML"] = back(msg, extra)
    return body

def post(body, idem):
    cmd = ["curl", "-sS", "-o", "-", "-w", "\n%{http_code}", "-X", "POST", f"{BASE}/postcards",
           "-H", f"x-api-key: {env('PRINT_API_KEY')}",
           "-H", "Content-Type: application/json",
           "-H", f"Idempotency-Key: {idem}",
           "--data-binary", "@-"]
    p = subprocess.run(cmd, input=json.dumps(body), capture_output=True, text=True, timeout=60)
    out = p.stdout.rsplit("\n", 1)
    text, code = (out[0], out[1]) if len(out) == 2 else (p.stdout, "000")
    return code, text, p.stderr

def main():
    dry = "--dry-run" in sys.argv
    only = None
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1].split(",")
    ids = [i for i in PEOPLE if not only or i in only]
    results = []
    for pid in ids:
        body = build(pid)
        idem = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{RUN_TAG}/{pid}"))
        if dry:
            print(json.dumps({"id": pid, "idem": idem, "body": body}, indent=1))
            continue
        code, text, err = post(body, idem)
        try:
            j = json.loads(text)
        except Exception:
            j = {"raw": text[:500]}
        r = {"person": pid, "http": code}
        if isinstance(j, dict):
            r.update({k: j.get(k) for k in ("id", "status", "live") if k in j})
            if "error" in j:
                r["error"] = j["error"]
            if "raw" in j:
                r["raw"] = j["raw"]
        if err:
            r["curl_err"] = err.strip()[:300]
        results.append(r)
        print(json.dumps(r), flush=True)
    if not dry:
        with open("send_results.json", "w") as f:
            json.dump(results, f, indent=1)

if __name__ == "__main__":
    main()
