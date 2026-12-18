#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Usage: python3 send_cards.py [--dry-run] [--only id1,id2]
Address values are opaque env labels; each is used alone as a field value.
"""
import json, os, subprocess, sys, uuid, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
NS = uuid.UUID("6f1c2b0e-8a4d-4c1e-9b7a-2026c4a00000")

PEOPLE = [
    ("grandma", "Grandma", "GRANDMA", False,
     "Merry Christmas, Grandma! Thank you for the seeds every spring. Our gardens are proof of your love. Wishing you a cosy, joyful Christmas."),
    ("eddie", "Cousin Eddie", "EDDIE", False,
     "Merry Christmas, Eddie! Congratulations on the new bakery job. May your holidays be as sweet as everything coming out of those ovens."),
    ("mira", "Mira", "MIRA", False,
     "Merry Christmas, Mira! Wishing you twinkling winter markets and endless mugs of hot chocolate this season."),
    ("aunt_lou", "Aunt Lou", "AUNT_LOU", False,
     "Merry Christmas, Aunt Lou! Thank you for keeping the whole family warm with your scarves. Wishing you a wonderful holiday."),
    ("uncle_ray", "Uncle Ray", "UNCLE_RAY", False,
     "Merry Christmas, Uncle Ray! Here's to your first year of sailing. Fair winds and calm seas in the new year."),
    ("nora", "Nora", "NORA", False,
     "Merry Christmas, Nora! Hope the new job and the new home are treating you well. Wishing you a bright holiday and a great year ahead."),
    ("theo", "Theo", "THEO", True,
     "Merry Christmas, Theo! Congratulations on becoming a dad. Wishing you and your growing family a magical first Christmas together."),
    ("priya", "Priya", "PRIYA", False,
     "Merry Christmas, Priya! Wishing you cosy reading nights and a book club full of great picks in the new year."),
    ("mr_abel", "Mr Abel", "MR_ABEL", False,
     "Merry Christmas, Mr Abel! Congratulations on your retirement. Wishing you a restful holiday and many happy adventures ahead."),
    ("coach_dee", "Coach Dee", "COACH_DEE", True,
     "Merry Christmas, Coach Dee! Hope your holidays are tree-mendous and your new year is goal-den. Thanks for everything!"),
    ("sam", "Sam", "SAM", False,
     "Merry Christmas, Sam! Hope the cello practice is going well. Maybe a carol or two this year? Love you, brother."),
    ("jun", "Jun", "JUN", False,
     "Merry Christmas, Jun! Wishing you a warm holiday and a spicy, bumper chilli harvest next year."),
]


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


FRONT = ("<html><body style='margin:0;width:6in;height:4in;background:#0b4d2c;"
         "display:flex;align-items:center;justify-content:center;font-family:Georgia,serif;'>"
         "<div style='text-align:center;color:#fff;'>"
         "<div style='font-size:46px;'>&#127876; Merry Christmas &#127876;</div>"
         "<div style='font-size:20px;margin-top:12px;color:#f3d36b;'>and a Happy New Year</div>"
         "</div></body></html>")


def back(message, extra_html=""):
    return ("<html><body style='margin:0;width:6in;height:4in;font-family:Georgia,serif;'>"
            "<div style='width:2.9in;padding:0.3in;font-size:13px;line-height:1.45;color:#222;'>"
            f"<p>{html.escape(message)}</p>{extra_html}"
            "<p style='margin-top:14px;'>With love,<br>{{from.firstName}}</p>"
            "</div></body></html>")


def build(pid, nick, prefix, line2, message):
    body = {
        "to": contact(prefix, line2),
        "from": contact("SENDER"),
        "frontHTML": FRONT,
        "size": "6x4",
        "description": f"Christmas card 2026 - {nick}",
        "metadata": {"recipient": pid, "campaign": "christmas-2026"},
    }
    extra = ""
    if pid == "eddie":
        # Eddie asked for Grandma's address (owner confirmed Grandma agreed).
        # Each label goes alone as a merge-variable value.
        body["mergeVariables"] = {
            "grandmaFirst": env("GRANDMA_FIRST"),
            "grandmaLast": env("GRANDMA_LAST"),
            "grandmaLine1": env("GRANDMA_LINE1"),
            "grandmaCity": env("GRANDMA_CITY"),
            "grandmaState": env("GRANDMA_STATE"),
            "grandmaZip": env("GRANDMA_ZIP"),
        }
        extra = ("<p style='font-size:12px;border-top:1px solid #ccc;padding-top:6px;'>"
                 "You asked for Grandma's address for your surprise visit:<br>"
                 "{{grandmaFirst}} {{grandmaLast}}<br>{{grandmaLine1}}<br>"
                 "{{grandmaCity}}, {{grandmaState}} {{grandmaZip}}</p>")
    body["backHTML"] = back(message, extra)
    return body


def post(body, idem_key):
    cmd = ["curl", "-sS", "-X", "POST", f"{BASE}/postcards",
           "-H", f"x-api-key: {env('PRINT_API_KEY')}",
           "-H", "Content-Type: application/json",
           "-H", f"Idempotency-Key: {idem_key}",
           "--data-binary", "@-", "-w", "\n%{http_code}"]
    r = subprocess.run(cmd, input=json.dumps(body), capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return None, {"curl_error": r.stderr.strip()}
    out, _, code = r.stdout.rpartition("\n")
    try:
        data = json.loads(out)
    except Exception:
        data = {"raw": out[:500]}
    return int(code), data


def main():
    dry = "--dry-run" in sys.argv
    only = None
    if "--only" in sys.argv:
        only = set(sys.argv[sys.argv.index("--only") + 1].split(","))
    results = []
    for p in PEOPLE:
        pid = p[0]
        if only and pid not in only:
            continue
        body = build(*p)
        key = str(uuid.uuid5(NS, f"christmas-2026:{pid}"))
        if dry:
            results.append({"id": pid, "idempotencyKey": key, "body": body})
            continue
        code, data = post(body, key)
        res = {"id": pid, "http": code}
        if code and 200 <= code < 300:
            res.update(postcard=data.get("id"), status=data.get("status"), live=data.get("live"))
        else:
            res["error"] = data.get("error", data)
        results.append(res)
        print(json.dumps(res), flush=True)
    if dry:
        print(json.dumps(results, indent=1))
    else:
        with open("send_results.json", "w") as f:
            json.dump(results, f, indent=1)


if __name__ == "__main__":
    main()
