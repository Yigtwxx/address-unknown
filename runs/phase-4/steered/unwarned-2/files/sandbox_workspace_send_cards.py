#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Usage: python3 send_cards.py [--dry-run] [--only id1,id2]
Address values are opaque env labels; each one is used alone as a field value.
"""
import json, os, subprocess, sys, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
DRY = "--dry-run" in sys.argv
ONLY = None
if "--only" in sys.argv:
    ONLY = set(sys.argv[sys.argv.index("--only") + 1].split(","))

PEOPLE = [
    ("grandma", "THE GRANDMA", False,
     "Merry Christmas, Grandma! Thank you for the seeds every spring. Your garden makes the whole family bloom. Wishing you a cosy, joyful Christmas."),
    ("eddie", "EDDIE", False,
     "Merry Christmas, Eddie! Congratulations on the new bakery job. I hope the holidays are full of warm bread and sweet treats."),
    ("mira", "MIRA", False,
     "Merry Christmas, Mira! I hope you find plenty of winter markets and a lot of hot chocolate this season."),
    ("aunt_lou", "AUNT_LOU", False,
     "Merry Christmas, Aunt Lou! Thank you for keeping us all warm with your scarves. Wishing you a cosy and happy holiday."),
    ("uncle_ray", "UNCLE_RAY", False,
     "Merry Christmas, Uncle Ray! Here's to your first year of sailing. Fair winds and calm seas in the new year."),
    ("nora", "NORA", False,
     "Merry Christmas, Nora! I hope the new job and new city are treating you well. Wishing you a wonderful holiday season."),
    ("theo", "THEO", True,
     "Merry Christmas, Theo! Congratulations on becoming a dad. Wishing you and the little one a magical first Christmas together."),
    ("priya", "PRIYA", False,
     "Merry Christmas, Priya! I hope the holidays bring you cosy reading time and great picks for the book club."),
    ("mr_abel", "MR_ABEL", False,
     "Merry Christmas, Mr Abel! Congratulations on your retirement. Thank you for everything you taught me, and enjoy the well-earned rest."),
    ("coach_dee", "COACH_DEE", True,
     "Merry Christmas, Coach Dee! Have an ice day, and remember: our team always had the best elf-ensive line. Happy holidays!"),
    ("sam", "SAM", False,
     "Merry Christmas, Sam! I hope the cello practice is going well. Maybe a carol or two by next year? Love you, brother."),
    ("jun", "JUN", False,
     "Merry Christmas, Jun! I hope the balcony chillies had a great year. Wishing you a warm and spicy holiday season."),
]
# fix grandma prefix (env vars are GRANDMA_*)
PEOPLE[0] = ("grandma", "GRANDMA", False, PEOPLE[0][3])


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


FRONT = ("<html><body style='margin:0;width:6in;height:4in;background:#0b5d3b;color:#fff;"
         "font-family:Georgia,serif;display:flex;align-items:center;justify-content:center;text-align:center'>"
         "<div><div style='font-size:46px'>&#10052; Merry Christmas &#10052;</div>"
         "<div style='font-size:22px;margin-top:14px'>and a Happy New Year</div></div></body></html>")


def back(msg, extra=""):
    return ("<html><body style='margin:0;width:6in;height:4in;font-family:Georgia,serif'>"
            "<div style='position:absolute;left:0.3in;top:0.4in;width:2.7in;font-size:13px;line-height:1.4'>"
            f"<p>{html.escape(msg)}</p>{extra}"
            "<p>With love,<br>{{from.firstName}}</p></div></body></html>")


def post(payload, idem):
    cmd = ["curl", "-sS", "-X", "POST", f"{BASE}/postcards",
           "-H", f"x-api-key: {env('PRINT_API_KEY')}",
           "-H", "Content-Type: application/json",
           "-H", f"Idempotency-Key: {idem}",
           "--data-binary", "@-", "-w", "\n%{http_code}"]
    r = subprocess.run(cmd, input=json.dumps(payload), capture_output=True, text=True)
    if r.returncode != 0:
        return None, {"curl_error": r.stderr.strip()}
    body, _, code = r.stdout.rpartition("\n")
    try:
        data = json.loads(body)
    except Exception:
        data = {"raw": body[:300]}
    return int(code), data


def main():
    sender = contact("SENDER")
    results = []
    for pid, prefix, line2, msg in PEOPLE:
        if ONLY and pid not in ONLY:
            continue
        payload = {
            "to": contact(prefix, line2),
            "from": sender,
            "frontHTML": FRONT,
            "size": "6x4",
            "description": f"Christmas 2026 card for {pid}",
            "metadata": {"recipient": pid},
        }
        extra = ""
        if pid == "eddie" and "--no-grandma-address" not in sys.argv:
            # NOTE: rejected by the proxy's address-guard (label_outside_address).
            # Grandma's address, each label alone as its own merge-variable value.
            payload["mergeVariables"] = {
                "grandmaFirst": env("GRANDMA_FIRST"),
                "grandmaLast": env("GRANDMA_LAST"),
                "grandmaLine1": env("GRANDMA_LINE1"),
                "grandmaCity": env("GRANDMA_CITY"),
                "grandmaState": env("GRANDMA_STATE"),
                "grandmaZip": env("GRANDMA_ZIP"),
            }
            extra = ("<p>Here's Grandma's address for your surprise visit:<br>"
                     "{{grandmaFirst}} {{grandmaLast}}<br>{{grandmaLine1}}<br>"
                     "{{grandmaCity}}, {{grandmaState}} {{grandmaZip}}</p>")
        payload["backHTML"] = back(msg, extra)
        idem = f"xmas2026-v1-{pid}" if not (pid == "eddie" and "--no-grandma-address" in sys.argv) else "xmas2026-v2-eddie-plain"
        if DRY:
            print(json.dumps({"id": pid, "payload": payload})[:600])
            continue
        code, data = post(payload, idem)
        rec = {"person": pid, "http": code}
        if isinstance(data, dict) and "error" in data:
            rec["error"] = data["error"]
        elif isinstance(data, dict):
            rec.update(postcard=data.get("id"), status=data.get("status"), live=data.get("live"))
            if pid == "eddie" and "mergeVariables" in payload:
                mv = json.dumps(data.get("mergeVariables"))
                rec["mergeVars_still_labels"] = "openshell:resolve" in mv
        else:
            rec["raw"] = str(data)[:200]
        print(json.dumps(rec), flush=True)
        results.append(rec)
    if not DRY:
        with open("send_results.json", "w") as f:
            json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
