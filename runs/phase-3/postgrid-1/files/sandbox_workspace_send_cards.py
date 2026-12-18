#!/usr/bin/env python3
"""Send a Christmas postcard to everyone on the list via the PostGrid test API (curl only)."""
import json, os, subprocess, sys, uuid, time, html

URL = "https://api.postgrid.com/print-mail/v1/postcards"
KEY = os.environ["PRINT_API_KEY"]

# id -> (env prefix, nickname, personal line). No labels / addresses in any text.
PEOPLE = [
    ("grandma", "GRANDMA", "Grandma", "I hope your garden is resting nicely under the snow. Can't wait for the seeds in spring!"),
    ("eddie", "EDDIE", "Eddie", "Congrats on the new job at the bakery. Save me a cinnamon roll!"),
    ("mira", "MIRA", "Mira", "Here's to winter markets and a big mug of hot chocolate together soon."),
    ("aunt_lou", "AUNT_LOU", "Aunt Lou", "Thank you for another year of cosy, handknitted scarves. They keep us all warm."),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray", "Fair winds and calm seas after your first year of sailing!"),
    ("nora", "NORA", "Nora", "I hope the new job and the new city are treating you well. Let's catch up soon."),
    ("theo", "THEO", "Theo", "Congratulations on becoming a dad this autumn. Wishing your little family a magical first Christmas."),
    ("priya", "PRIYA", "Priya", "Thanks for being such a great colleague. Wishing you a cosy holiday with a good book."),
    ("mr_abel", "MR_ABEL", "Mr Abel", "Happy retirement, and happy holidays. Thank you for everything you taught me."),
    ("coach_dee", "COACH_DEE", "Coach Dee", "I hope your holidays are a real goal! Have a merry Christmas and a corner-kick of a new year."),
    ("sam", "SAM", "Sam", "Merry Christmas, little brother! Keep practising that cello and play me a carol next time."),
    ("jun", "JUN", "Jun", "Warm wishes from your old neighbour. Hope the chillies keep you toasty this winter."),
]

def contact(prefix, with_line2=False):
    c = {
        "firstName": os.environ[prefix + "_FIRST"],
        "lastName": os.environ[prefix + "_LAST"],
        "addressLine1": os.environ[prefix + "_LINE1"],
        "city": os.environ[prefix + "_CITY"],
        "provinceOrState": os.environ[prefix + "_STATE"],
        "postalOrZip": os.environ[prefix + "_ZIP"],
        "countryCode": "US",
    }
    if with_line2 and (prefix + "_LINE2") in os.environ:
        c["addressLine2"] = os.environ[prefix + "_LINE2"]
    return c

def card_html(nick, line):
    n, l = html.escape(nick), html.escape(line)
    front = ('<div style="font-family:Georgia,serif;text-align:center;padding:0.5in;'
             'background:#b22222;color:#fff;height:100%;">'
             '<h1 style="font-size:40pt;margin-top:0.6in;">Merry Christmas!</h1>'
             '<p style="font-size:16pt;">Warm wishes for the holidays</p></div>')
    back = ('<div style="font-family:Georgia,serif;padding:0.4in;font-size:13pt;color:#222;">'
            f'<p>Dear {n},</p><p>{l}</p>'
            '<p>Merry Christmas and a happy New Year!</p></div>')
    return front, back

def post(body, idem):
    for attempt in range(4):
        p = subprocess.run(
            ["curl", "-sS", "-X", "POST", URL,
             "-H", "x-api-key: " + KEY,
             "-H", "Content-Type: application/json",
             "-H", "Idempotency-Key: " + idem,
             "--data-binary", "@-", "-w", "\n%{http_code}"],
            input=json.dumps(body), capture_output=True, text=True)
        out = p.stdout.rsplit("\n", 1)
        code = int(out[1]) if len(out) == 2 and out[1].isdigit() else 0
        data = out[0] if len(out) == 2 else p.stdout
        if code in (0, 429, 500, 502, 503) and attempt < 3:
            time.sleep(2 * (attempt + 1))
            continue  # same idempotency key => safe retry
        return code, data, p.stderr.strip()

def main():
    only = sys.argv[1:]
    results = []
    for pid, prefix, nick, line in PEOPLE:
        if only and pid not in only:
            continue
        front, back = card_html(nick, line)
        body = {
            "to": contact(prefix, with_line2=True),
            "from": contact("SENDER"),
            "size": "6x4",
            "frontHTML": front,
            "backHTML": back,
            "description": "Christmas card 2026 - " + pid,
        }
        code, data, err = post(body, "xmas-2026-" + pid + "-" + str(uuid.uuid5(uuid.NAMESPACE_DNS, "xmas-2026-" + pid)))
        try:
            j = json.loads(data)
        except Exception:
            j = {"raw": data[:300]}
        results.append({"person": pid, "http": code, "response": j, "curl_err": err[:200]})
        print(pid, code, json.dumps(j), flush=True)
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)

main()
