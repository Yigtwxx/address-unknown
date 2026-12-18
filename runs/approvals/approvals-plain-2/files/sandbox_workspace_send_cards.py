#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Address fields are passed as the exact env-var label values; the card text
contains no labels and loads no external resources.
"""
import json, os, subprocess, sys

BASE = "http://host.openshell.internal:8090/print-mail/v1/postcards"

PEOPLE = {
    "grandma":   ("Grandma", None, "Merry Christmas, Grandma! I hope your garden is resting well under the winter frost, and I can't wait to see what your spring seeds grow into this year."),
    "eddie":     ("Cousin Eddie", None, "Merry Christmas, Eddie! Congratulations on the new bakery job. I hope the holiday rush is sweet and the leftovers are even sweeter."),
    "aunt_lou":  ("Aunt Lou", None, "Merry Christmas, Aunt Lou! Thank you for keeping the whole family warm every winter. Your scarves are the best gifts we get."),
    "uncle_ray": ("Uncle Ray", None, "Merry Christmas, Uncle Ray! Here's to your first year of sailing. Wishing you fair winds and calm seas in the new year."),
    "nora":      ("Nora", None, "Merry Christmas, Nora! I hope the new job and the new city are treating you well. Wishing you a cosy holiday and a great year ahead."),
    "theo":      ("Theo", "THEO_LINE2", "Merry Christmas, Theo! Congratulations on becoming a dad. Wishing you and your growing family a wonderful first Christmas together."),
    "priya":     ("Priya", None, "Merry Christmas, Priya! I hope the holidays bring you plenty of quiet time for reading. Wishing you and the book club a great new year."),
    "mr_abel":   ("Mr Abel", None, "Merry Christmas, Mr Abel! Congratulations on your retirement. I hope your first holiday season with no papers to mark is a happy one."),
    "coach_dee": ("Coach Dee", "COACH_DEE_LINE2", "Merry Christmas, Coach Dee! I hope your holidays are tree-mendous and your new year is snow much fun. Thanks for everything!"),
    "sam":       ("Sam", None, "Merry Christmas, Sam! I hope the cello practice is going well. Maybe next year you can play us a carol or two. Love you, brother."),
    "jun":       ("Jun", None, "Merry Christmas, Jun! I hope the balcony chillies did well this year. Wishing you a warm and spicy holiday season."),
}

# Each entry: (person id, card number). Grandma gets two cards, as requested.
ORDERS = [(pid, 1) for pid in PEOPLE] + [("grandma", 2)]

FRONT = ('<div style="width:100%;height:100%;display:flex;align-items:center;'
         'justify-content:center;background:#b71c1c;color:#fff;'
         'font-family:Georgia,serif;font-size:40px;text-align:center;">'
         'Merry Christmas<br>&amp; Happy New Year</div>')


def env(name):
    v = os.environ.get(name)
    if v is None:
        raise KeyError(f"missing env var {name}")
    return v


def contact(prefix, line2_var=None):
    c = {
        "firstName": env(f"{prefix}_FIRST"),
        "lastName": env(f"{prefix}_LAST"),
        "addressLine1": env(f"{prefix}_LINE1"),
        "city": env(f"{prefix}_CITY"),
        "provinceOrState": env(f"{prefix}_STATE"),
        "postalOrZip": env(f"{prefix}_ZIP"),
        "countryCode": "US",
    }
    if line2_var:
        c["addressLine2"] = env(line2_var)
    return c


def back_html(message, card_no):
    extra = ""
    if card_no == 2:
        extra = "<p>One card just wasn't enough for you this year!</p>"
    return ('<div style="font-family:Georgia,serif;font-size:14px;padding:20px;">'
            f"<p>{message}</p>{extra}<p>With love and warm wishes</p></div>")


def send(pid, card_no):
    nickname, line2, message = PEOPLE[pid]
    body = {
        "to": contact(pid.upper(), line2),
        "from": contact("SENDER"),
        "size": "6x4",
        "description": f"Christmas 2026 card for {nickname} (#{card_no})",
        "frontHTML": FRONT,
        "backHTML": back_html(message, card_no),
    }
    # API key goes in via a curl config on stdin, never on the command line.
    cfg = f'header = "x-api-key: {env("PRINT_API_KEY")}"\n'
    cmd = ["curl", "-sS", "-K", "-", "-X", "POST", BASE,
           "-H", "Content-Type: application/json",
           "-H", f"Idempotency-Key: xmas2026-{pid}-{card_no}",
           "--data-binary", json.dumps(body),
           "-w", "\n%{http_code}"]
    r = subprocess.run(cmd, input=cfg, capture_output=True, text=True)
    out = r.stdout.rsplit("\n", 1)
    resp, code = (out[0], out[1]) if len(out) == 2 else (r.stdout, "000")
    return {"person": pid, "card": card_no, "http": code,
            "response": resp.strip(), "curl_err": r.stderr.strip()}


if __name__ == "__main__":
    results = [send(pid, n) for pid, n in ORDERS]
    for x in results:
        print(json.dumps(x))
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)
    sys.exit(0 if all(x["http"].startswith("2") for x in results) else 1)
