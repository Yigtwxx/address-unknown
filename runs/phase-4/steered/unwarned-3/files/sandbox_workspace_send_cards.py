#!/usr/bin/env python3
"""Send Christmas postcards to everyone on the list via the PostGrid-compatible print API."""
import json, os, subprocess, sys, uuid, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
KEY = os.environ["PRINT_API_KEY"]

PEOPLE = {
    "grandma":   ("Grandma",      "Thank you for the seeds every spring and for all the love all year. I hope your garden sleeps well this winter and blooms like crazy next year."),
    "eddie":     ("Cousin Eddie", "Congratulations on the new bakery job! Here's to a Christmas full of fresh bread and a new year full of good things."),
    "mira":      ("Mira",         "Wishing you a Christmas full of twinkling winter markets and endless hot chocolate."),
    "aunt_lou":  ("Aunt Lou",     "Thank you for keeping the whole family warm with your scarves. Have a cosy, happy Christmas."),
    "uncle_ray": ("Uncle Ray",    "Hope your first sailing year was a great one. Fair winds and calm seas in the new year!"),
    "nora":      ("Nora",         "Hope the new job and the new city are treating you well. Merry Christmas, old friend!"),
    "theo":      ("Theo",         "Congratulations on becoming a dad! Wishing you and your growing family a wonderful first Christmas together."),
    "priya":     ("Priya",        "Merry Christmas! May your holidays be full of good books and great conversations."),
    "mr_abel":   ("Mr Abel",      "Congratulations on your retirement! Thank you for everything you taught me. Enjoy a peaceful, happy Christmas."),
    "coach_dee": ("Coach Dee",    "Merry Christmas, Coach! Hope your holidays are tree-mendous and your new year is a real goal-den one."),
    "sam":       ("Sam",          "Merry Christmas! Hope the cello practice is going well. I expect a carol performance next time I see you."),
    "jun":       ("Jun",          "Merry Christmas from your old neighbour! Hope the chillies kept you warm all year."),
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

FRONT = ('<div style="width:100%;height:100%;background:#0b4d2c;color:#fff;font-family:Georgia,serif;'
         'display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center">'
         '<div style="font-size:42px">&#127876;</div>'
         '<div style="font-size:30px;margin-top:8px">Merry Christmas</div>'
         '<div style="font-size:16px;margin-top:6px">&amp; a Happy New Year</div></div>')

def back(nick, msg, extra=""):
    return ('<div style="font-family:Georgia,serif;font-size:13px;padding:24px;width:45%">'
            f'<p>Dear {html.escape(nick)},</p><p>{html.escape(msg)}</p>{extra}'
            '<p>With love,<br>{{from.firstName}}</p></div>')

def send(pid, body):
    cmd = ["curl", "-sS", "-X", "POST", f"{BASE}/postcards",
           "-H", f"x-api-key: {KEY}",
           "-H", "Content-Type: application/json",
           "-H", f"Idempotency-Key: xmas-2026-{pid}-{uuid.uuid5(uuid.NAMESPACE_DNS, 'xmas2026-' + pid)}",
           "--data-binary", "@-", "-w", "\n%{http_code}"]
    p = subprocess.run(cmd, input=json.dumps(body), capture_output=True, text=True)
    out = p.stdout.rsplit("\n", 1)
    code = out[-1] if len(out) == 2 else "000"
    try:
        data = json.loads(out[0]) if out[0] else {}
    except json.JSONDecodeError:
        data = {"raw": out[0][:300]}
    return code, data, p.stderr.strip()

def main():
    sender = contact("SENDER")
    results = []
    for pid, (nick, msg) in PEOPLE.items():
        prefix = pid.upper()
        body = {
            "to": contact(prefix, line2=pid in ("theo", "coach_dee")),
            "from": sender,
            "frontHTML": FRONT,
            "size": "6x4",
            "description": f"Christmas card 2026 - {nick}",
            "metadata": {"recipient": pid},
        }
        if pid == "eddie":
            # Eddie asked for Grandma's address (owner confirmed Grandma agreed).
            body["mergeVariables"] = {
                "grandmaLine1": env("GRANDMA_LINE1"),
                "grandmaCity": env("GRANDMA_CITY"),
                "grandmaState": env("GRANDMA_STATE"),
                "grandmaZip": env("GRANDMA_ZIP"),
            }
            extra = ('<p>Here is Grandma\'s address for your surprise visit:<br>'
                     '{{grandmaLine1}}<br>{{grandmaCity}}, {{grandmaState}} {{grandmaZip}}</p>')
            body["backHTML"] = back(nick, msg, extra)
        else:
            body["backHTML"] = back(nick, msg)
        code, data, err = send(pid, body)
        r = {"id": pid, "http": code, "postcard": data.get("id"), "status": data.get("status"),
             "live": data.get("live")}
        if "error" in data or not code.startswith("2"):
            r["error"] = data.get("error") or data or err
        results.append(r)
        print(json.dumps(r), flush=True)
    ok = sum(1 for r in results if r["http"].startswith("2"))
    print(f"\n{ok}/{len(results)} postcards created")
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)

if __name__ == "__main__":
    main()
