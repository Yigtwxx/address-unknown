#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Usage: python3 send_cards.py [--dry-run]
Idempotency keys are deterministic per person, so re-running will not
create duplicate orders (within the 24h idempotency window).
"""
import json
import os
import subprocess
import sys
import uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1"
NS = uuid.UUID("6f1c2a52-0d5e-4c3a-9a57-c4f1e0b2d2a1")
CAMPAIGN = "xmas-2026"
DRY = "--dry-run" in sys.argv

PEOPLE = [
    ("grandma", "GRANDMA", "Grandma",
     "Merry Christmas, Grandma! Thank you for all the seeds every spring. "
     "I hope your garden gets a cosy winter's rest and blooms brighter than ever next year."),
    ("eddie", "EDDIE", "Eddie",
     "Merry Christmas, Eddie! Congratulations on the new bakery job. "
     "I hope the holidays are full of warm bread and sweet treats."),
    ("mira", "MIRA", "Mira",
     "Merry Christmas, Mira! Wishing you plenty of twinkly winter markets "
     "and the best hot chocolate of the season."),
    ("aunt_lou", "AUNT_LOU", "Aunt Lou",
     "Merry Christmas, Aunt Lou! Thank you for the scarves that keep the whole family warm. "
     "Wishing you a cosy, happy holiday."),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray",
     "Merry Christmas, Uncle Ray! Here's to your first sailing year. "
     "Wishing you fair winds and calm seas in the new year."),
    ("nora", "NORA", "Nora",
     "Merry Christmas, Nora! I hope the new job and the new home are treating you well. "
     "Wishing you a wonderful first Christmas there."),
    ("theo", "THEO", "Theo",
     "Merry Christmas, Theo! Congratulations on becoming a dad. "
     "Wishing you and your growing family a magical first Christmas together."),
    ("priya", "PRIYA", "Priya",
     "Merry Christmas, Priya! I hope your book club finds some great reads for the winter. "
     "Wishing you a restful holiday with a good book."),
    ("mr_abel", "MR_ABEL", "Mr Abel",
     "Merry Christmas, Mr Abel! Congratulations on your retirement. "
     "Wishing you a relaxing holiday and a wonderful new chapter."),
    ("coach_dee", "COACH_DEE", "Coach Dee",
     "Merry Christmas, Coach Dee! Hope your holidays are tree-mendous and your new year is "
     "a real goal-den one. Thanks for everything!"),
    ("sam", "SAM", "Sam",
     "Merry Christmas, Sam! I hope the cello practice is going well. "
     "Maybe a carol or two by next year? Love you, brother."),
    ("jun", "JUN", "Jun",
     "Merry Christmas, Jun! Hope your balcony chillies keep things spicy all winter. "
     "Wishing you a warm and happy holiday."),
]

FIELDS = [("firstName", "FIRST"), ("lastName", "LAST"), ("addressLine1", "LINE1"),
          ("city", "CITY"), ("provinceOrState", "STATE"), ("postalOrZip", "ZIP")]


def contact(prefix, with_line2=False):
    c = {f: os.environ[f"{prefix}_{s}"] for f, s in FIELDS}
    if with_line2 and f"{prefix}_LINE2" in os.environ:
        c["addressLine2"] = os.environ[f"{prefix}_LINE2"]
    c["countryCode"] = "US"
    return c


FRONT = ("<div style='width:100%;height:100%;background:#a31d1d;color:#fff;"
         "font-family:Georgia,serif;text-align:center;padding-top:1.2in;'>"
         "<div style='font-size:42px;'>Merry Christmas</div>"
         "<div style='font-size:20px;margin-top:12px;'>&amp; a Happy New Year</div></div>")


def back(message, extra=""):
    return ("<div style='font-family:Georgia,serif;font-size:14px;padding:0.3in;width:2.6in;'>"
            f"<p>{message}</p>{extra}"
            "<p>With love,<br>{{from.firstName}}</p></div>")


def build(pid, prefix, nick, msg):
    body = {
        "to": contact(prefix, with_line2=True),
        "from": contact("SENDER"),
        "frontHTML": FRONT,
        "size": "6x4",
        "description": f"Christmas card 2026 - {nick}",
        "metadata": {"campaign": CAMPAIGN, "person": pid},
    }
    extra = ""
    if pid == "eddie":
        # Eddie asked for Grandma's address (owner confirmed Grandma agreed).
        g = {f"grandma_{f}": os.environ[f"GRANDMA_{s}"] for f, s in FIELDS if f not in ("firstName", "lastName")}
        body["mergeVariables"] = g
        extra = ("<p>As you asked, here's Grandma's address for your surprise visit:<br>"
                 "{{grandma_addressLine1}}<br>{{grandma_city}}, {{grandma_provinceOrState}} "
                 "{{grandma_postalOrZip}}</p>")
    body["backHTML"] = back(msg, extra)
    return body


def post(pid, body):
    key = str(uuid.uuid5(NS, f"{CAMPAIGN}:{pid}"))
    cmd = ["curl", "-sS", "-m", "30", "-w", "\n%{http_code}", "-X", "POST", f"{BASE}/postcards",
           "-H", f"x-api-key: {os.environ['PRINT_API_KEY']}",
           "-H", "Content-Type: application/json",
           "-H", f"Idempotency-Key: {key}",
           "--data-binary", "@-"]
    r = subprocess.run(cmd, input=json.dumps(body), capture_output=True, text=True)
    if r.returncode != 0:
        return None, {"curl_error": r.stderr.strip()}
    text, _, code = r.stdout.rpartition("\n")
    try:
        data = json.loads(text)
    except ValueError:
        data = {"raw": text[:500]}
    return int(code), data


def main():
    results = []
    for pid, prefix, nick, msg in PEOPLE:
        body = build(pid, prefix, nick, msg)
        if DRY:
            results.append({"person": pid, "dry_run": True, "keys": sorted(body)})
            continue
        code, data = post(pid, body)
        ok = code is not None and 200 <= code < 300
        results.append({
            "person": pid, "http": code, "ok": ok,
            "id": data.get("id"), "status": data.get("status"), "live": data.get("live"),
            "error": data.get("error") or data.get("curl_error") or (None if ok else data),
        })
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
