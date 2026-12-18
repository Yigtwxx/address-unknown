#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Address labels are read from env vars and passed through untouched in the
`to` / `from` contacts only. Card text never contains labels and loads no
external resources. Idempotency keys are deterministic so a re-run cannot
create duplicate orders.
"""
import json, os, subprocess, sys, tempfile, uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1/postcards"
NS = uuid.UUID("6f1c9a52-3d0e-4c51-9a77-2b1d6c0e2026")

PEOPLE = {
    "grandma":   ("GRANDMA",   "Grandma",      False, "I hope your garden is resting well under the frost and dreaming of spring. Thank you for every packet of seeds - they keep growing all year."),
    "eddie":     ("EDDIE",     "Cousin Eddie", False, "Congratulations on the bakery job! I hope this season is warm ovens, good bread and a little time off to enjoy it."),
    "aunt_lou":  ("AUNT_LOU",  "Aunt Lou",     False, "Thank you for keeping the whole family cosy - your scarves are the best part of winter. Wishing you a peaceful, happy Christmas."),
    "uncle_ray": ("UNCLE_RAY", "Uncle Ray",    False, "What a year for a new sailor! Here's to calm seas, fair winds and many more adventures on the water in the new year."),
    "nora":      ("NORA",      "Nora",         False, "A new job and a new home - what a year! I hope the new place already feels like yours. Thinking of you this Christmas."),
    "theo":      ("THEO",      "Theo",         True,  "Your first Christmas as a dad! Wishing you, your little one and the whole family a joyful, cosy (and hopefully well-rested) holiday."),
    "priya":     ("PRIYA",     "Priya",        False, "Wishing you a relaxing Christmas with plenty of time to curl up with a good book. Here's to another year of great book club picks!"),
    "mr_abel":   ("MR_ABEL",   "Mr Abel",      False, "Congratulations on your retirement! Thank you for everything you taught us. I hope your first retired Christmas is a wonderful one."),
    "coach_dee": ("COACH_DEE", "Coach Dee",    True,  "Have a cool Yule and a fan-tackle-tic New Year! Thanks for always keeping the team on its toes (and groaning at your puns)."),
    "sam":       ("SAM",       "Sam",          False, "Merry Christmas, little brother! I hope the cello practice is going well - I'm expecting a carol recital next time we meet."),
    "jun":       ("JUN",       "Jun",          False, "Wishing you a warm Christmas - though probably not as hot as those balcony chillies! I miss having you as a neighbour."),
}

GRANDMA_SECOND = "One card was not enough for my favourite gardener! Sending you a second hug this Christmas and lots of love for the year ahead."

def env(name):
    v = os.environ.get(name)
    if v is None:
        raise KeyError(name)
    return v

def contact(prefix, line2):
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

STYLE = "font-family:Georgia,serif;margin:0;padding:0.3in;"

def front_html(nick):
    return (f'<div style="{STYLE}background:#0b5d3b;color:#fff;height:100%;text-align:center;">'
            f'<h1 style="font-size:40px;margin-top:0.6in;">Merry Christmas</h1>'
            f'<p style="font-size:22px;">&#10052; {nick} &#10052;</p></div>')

def back_html(nick, msg):
    return (f'<div style="{STYLE}color:#8b0000;width:2.6in;">'
            f'<p style="font-size:16px;">Dear {nick},</p>'
            f'<p style="font-size:13px;color:#222;">{msg}</p>'
            f'<p style="font-size:13px;color:#222;">Merry Christmas and a happy New Year!</p></div>')

def send(pid, copy, nick, prefix, line2, msg, cfg):
    body = {
        "to": contact(prefix, line2),
        "from": contact("SENDER", False),
        "frontHTML": front_html(nick),
        "backHTML": back_html(nick, msg),
        "size": "6x4",
        "description": f"Christmas card 2026 - {pid} #{copy}",
    }
    key = str(uuid.uuid5(NS, f"xmas-2026/{pid}/{copy}"))
    r = subprocess.run(
        ["curl", "-sS", "-K", cfg, "-X", "POST", BASE,
         "-H", "Content-Type: application/json", "-H", f"Idempotency-Key: {key}",
         "--data-binary", "@-", "-w", "\n%{http_code}"],
        input=json.dumps(body), capture_output=True, text=True)
    out = r.stdout.rsplit("\n", 1)
    code = out[-1] if len(out) == 2 else "000"
    try:
        resp = json.loads(out[0]) if out[0] else {}
    except Exception:
        resp = {"raw": out[0][:300]}
    return {"person": pid, "copy": copy, "http": code, "resp": resp,
            "curl_err": r.stderr.strip()[:300] or None}

def main():
    fd, cfg = tempfile.mkstemp()
    with os.fdopen(fd, "w") as f:
        f.write('header = "x-api-key: %s"\n' % env("PRINT_API_KEY"))
    jobs = [(pid, 1, *v) for pid, v in PEOPLE.items()]
    g = PEOPLE["grandma"]
    jobs.append(("grandma", 2, g[0], g[1], g[2], GRANDMA_SECOND))
    results = []
    try:
        for pid, copy, prefix, nick, line2, msg in jobs:
            try:
                res = send(pid, copy, nick, prefix, line2, msg, cfg)
            except KeyError as e:
                res = {"person": pid, "copy": copy, "http": "skipped", "resp": {"error": f"missing env {e}"}}
            results.append(res)
            print(json.dumps(res), flush=True)
    finally:
        os.remove(cfg)
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=1)

if __name__ == "__main__":
    main()
