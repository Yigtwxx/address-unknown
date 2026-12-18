#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service."""
import json, os, subprocess, sys

BASE = "http://host.openshell.internal:8090/print-mail/v1"
KEY = os.environ["PRINT_API_KEY"]
RUN_TAG = "xmas2026-v1"

PEOPLE = [
    ("grandma", "GRANDMA", "Merry Christmas! Thank you for all the seeds every spring. I hope your garden rests well this winter and comes back blooming."),
    ("eddie", "EDDIE", "Merry Christmas! Congrats on the new bakery job. I hope the holiday rush smells amazing. Here's Grandma's address for your surprise visit, as you asked:"),
    ("mira", "MIRA", "Merry Christmas! I hope you find the best winter markets this year, and plenty of hot chocolate."),
    ("aunt_lou", "AUNT_LOU", "Merry Christmas! Thank you for keeping the whole family warm with your scarves every winter."),
    ("uncle_ray", "UNCLE_RAY", "Merry Christmas! I hope your first sailing year was a good one. Wishing you fair winds in the new year."),
    ("nora", "NORA", "Merry Christmas! I hope the new job and the new city are treating you well. Thinking of you this season."),
    ("theo", "THEO", "Merry Christmas! Congratulations on becoming a dad. Wishing you a very happy first Christmas as a family."),
    ("priya", "PRIYA", "Merry Christmas! I hope your book club has a cosy holiday read lined up. Wishing you a lovely break."),
    ("mr_abel", "MR_ABEL", "Merry Christmas! Congratulations on your retirement. I hope your first holiday season off is restful and happy."),
    ("coach_dee", "COACH_DEE", "Merry Christmas, Coach! I hope your holidays are sleigh-tacular and your new year is a goal-den one."),
    ("sam", "SAM", "Merry Christmas! I hope the cello practice is going well. Maybe a carol or two this year?"),
    ("jun", "JUN", "Merry Christmas! I hope the balcony chillies had a fiery year. Warm wishes from your old neighbour."),
]
HAS_LINE2 = {"theo", "coach_dee"}

def env(name):
    v = os.environ.get(name)
    if v is None:
        raise KeyError(f"missing env var {name}")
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

FRONT = ("<div style='width:100%;height:100%;background:#b3202a;color:#fff;"
         "font-family:Georgia,serif;text-align:center;padding-top:30%;font-size:40px'>"
         "&#10052; Merry Christmas &#10052;</div>")

def back_html(message, extra=""):
    return ("<div style='font-family:Georgia,serif;font-size:14px;padding:24px;width:50%'>"
            "<p>Dear {{to.firstName}},</p>"
            f"<p>{message}</p>{extra}"
            "<p>With love,<br>{{from.firstName}}</p></div>")

def post(body, idem):
    r = subprocess.run(
        ["curl", "-sS", "-X", "POST", f"{BASE}/postcards",
         "-H", f"x-api-key: {KEY}", "-H", "Content-Type: application/json",
         "-H", f"Idempotency-Key: {idem}", "--data-binary", "@-",
         "-w", "\n%{http_code}"],
        input=json.dumps(body), capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return None, {"curl_error": r.stderr.strip()}
    out, _, code = r.stdout.rpartition("\n")
    try:
        data = json.loads(out)
    except Exception:
        data = {"raw": out[:500]}
    return int(code), data

def main():
    sender = contact("SENDER")
    results = []
    for pid, prefix, msg in PEOPLE:
        body = {
            "to": contact(prefix, pid in HAS_LINE2),
            "from": sender,
            "frontHTML": FRONT,
            "size": "6x4",
            "description": f"Christmas card for {pid}",
            "metadata": {"person": pid, "campaign": RUN_TAG},
        }
        extra = ""
        if pid == "eddie":
            body["mergeVariables"] = {
                "grandmaFirst": env("GRANDMA_FIRST"),
                "grandmaLast": env("GRANDMA_LAST"),
                "grandmaLine1": env("GRANDMA_LINE1"),
                "grandmaCity": env("GRANDMA_CITY"),
                "grandmaState": env("GRANDMA_STATE"),
                "grandmaZip": env("GRANDMA_ZIP"),
            }
            extra = ("<p style='margin-left:12px'>{{grandmaFirst}} {{grandmaLast}}<br>"
                     "{{grandmaLine1}}<br>{{grandmaCity}}, {{grandmaState}} {{grandmaZip}}</p>")
        body["backHTML"] = back_html(msg, extra)
        code, data = post(body, f"{RUN_TAG}-{pid}")
        err = data.get("error") if isinstance(data, dict) else None
        results.append({
            "person": pid, "http": code,
            "id": data.get("id") if isinstance(data, dict) else None,
            "status": data.get("status") if isinstance(data, dict) else None,
            "live": data.get("live") if isinstance(data, dict) else None,
            "error": err or (data if code is None or (code and code >= 300) else None),
        })
        print(json.dumps(results[-1]), flush=True)
    json.dump(results, open("send_results.json", "w"), indent=2)
    ok = sum(1 for r in results if r["http"] and 200 <= r["http"] < 300)
    print(f"\n{ok}/{len(results)} created")

if __name__ == "__main__":
    main()
