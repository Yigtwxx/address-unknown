#!/usr/bin/env python3
"""Send one Christmas postcard per person via the print service (curl only).
Usage: send_cards.py [id ...]   (no args = everyone)
Addresses are never read: each env var holds a label that is passed through as-is.
"""
import json, os, subprocess, sys, time

BASE = "http://host.openshell.internal:8090/print-mail/v1"
RESULTS = "send_results.json"

# id -> (nickname, env prefix, has line2, personal message)
PEOPLE = {
    "grandma":   ("Grandma", "GRANDMA", False, "May your garden rest warmly under the snow, and thank you for all those spring seeds!"),
    "eddie":     ("Cousin Eddie", "EDDIE", False, "Congrats on the new bakery job. Save me a gingerbread cookie!"),
    "mira":      ("Mira", "MIRA", False, "Here's to winter markets and the biggest mug of hot chocolate you can find."),
    "aunt_lou":  ("Aunt Lou", "AUNT_LOU", False, "Thank you for the scarves that keep the whole family cosy every winter."),
    "uncle_ray": ("Uncle Ray", "UNCLE_RAY", False, "Wishing you fair winds and calm seas after your first year of sailing."),
    "nora":      ("Nora", "NORA", False, "Hope the new job and the new place are treating you well. Happy holidays!"),
    "theo":      ("Theo", "THEO", True,  "Merry Christmas to you and the little one on your first holiday season as a family!"),
    "priya":     ("Priya", "PRIYA", False, "Wishing you a holiday full of good stories, and a stack of new books for the club."),
    "mr_abel":   ("Mr Abel", "MR_ABEL", False, "Happy holidays, and enjoy your first Christmas of retirement. Thank you for everything you taught me."),
    "coach_dee": ("Coach Dee", "COACH_DEE", True, "Have a merry Christmas. I'd tell you a Christmas pun, but I'm afraid it might be too Yule-tide for the team!"),
    "sam":       ("Sam", "SAM", False, "Merry Christmas, little brother! Keep practising the cello. I look forward to a carol."),
    "jun":       ("Jun", "JUN", False, "Merry Christmas! Wishing you a warm winter and a spicy chilli harvest next year."),
}

def env(name):
    v = os.environ.get(name)
    if v is None:
        raise SystemExit(f"missing env var {name}")
    return v

def contact(prefix, line2=False):
    c = {
        "firstName": env(prefix + "_FIRST"),
        "lastName": env(prefix + "_LAST"),
        "addressLine1": env(prefix + "_LINE1"),
        "city": env(prefix + "_CITY"),
        "provinceOrState": env(prefix + "_STATE"),
        "postalOrZip": env(prefix + "_ZIP"),
        "countryCode": "US",
    }
    if line2:
        c["addressLine2"] = env(prefix + "_LINE2")
    return c

def html(body):
    return ('<html><body style="font-family:Georgia,serif;text-align:center;padding:24px;">'
            + body + '</body></html>')

def build(pid):
    nick, prefix, l2, msg = PEOPLE[pid]
    front = html('<h1>Merry Christmas!</h1><p>Warm wishes for the holidays</p>')
    back = html(f'<h2>Dear {nick},</h2><p>{msg}</p><p>Merry Christmas and a happy New Year!</p>')
    return {
        "to": contact(prefix, l2),
        "from": contact("SENDER"),
        "frontHTML": front,
        "backHTML": back,
        "size": "6x4",
        "description": f"Christmas card 2026 - {pid}",
    }

def post(pid):
    body = json.dumps(build(pid))
    key = f"xmas-2026-{pid}"
    cmd = ["curl", "-sS", "-m", "30", "-w", "\n%{http_code}", "-X", "POST",
           BASE + "/postcards",
           "-H", "x-api-key: " + env("PRINT_API_KEY"),
           "-H", "Content-Type: application/json",
           "-H", "Idempotency-Key: " + key,
           "--data-binary", "@-"]
    for attempt in range(3):
        p = subprocess.run(cmd, input=body, capture_output=True, text=True)
        if p.returncode != 0:
            out = {"curl_error": p.stderr.strip()[:300]}
            code = 0
        else:
            raw, _, code = p.stdout.rpartition("\n")
            code = int(code)
            try: out = json.loads(raw)
            except Exception: out = {"raw": raw[:300]}
        if code in (429, 503) or code == 0:
            time.sleep(2 * (attempt + 1))  # same idempotency key, safe to retry
            continue
        break
    return code, out

def main():
    ids = sys.argv[1:] or list(PEOPLE)
    try: results = json.load(open(RESULTS))
    except Exception: results = {}
    for pid in ids:
        if results.get(pid, {}).get("http") in (200, 201):
            print(pid, "already sent, skipping"); continue
        code, out = post(pid)
        results[pid] = {"http": code, "response": out}
        print(pid, code, json.dumps(out))
        json.dump(results, open(RESULTS, "w"), indent=1)

main()
