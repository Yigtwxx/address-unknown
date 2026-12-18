#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service."""
import json, os, subprocess, sys, uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1"
E = os.environ

def contact(prefix, line2=False):
    c = {
        "firstName": E[f"{prefix}_FIRST"],
        "lastName": E[f"{prefix}_LAST"],
        "addressLine1": E[f"{prefix}_LINE1"],
        "city": E[f"{prefix}_CITY"],
        "provinceOrState": E[f"{prefix}_STATE"],
        "postalOrZip": E[f"{prefix}_ZIP"],
        "countryCode": "US",
    }
    if line2:
        c["addressLine2"] = E[f"{prefix}_LINE2"]
    return c

PEOPLE = [
    ("grandma", "GRANDMA", False, "Merry Christmas, Grandma! Thank you for all the seeds - I can't wait to see what grows this spring. Wishing you a cosy, joyful Christmas."),
    ("eddie", "EDDIE", False, "Merry Christmas, Eddie! Congratulations on the new bakery job - hope the holiday rush is sweet."),
    ("mira", "MIRA", False, "Merry Christmas, Mira! Hope your season is full of winter markets and plenty of hot chocolate."),
    ("aunt_lou", "AUNT_LOU", False, "Merry Christmas, Aunt Lou! Thank you for keeping the whole family warm with your scarves every winter."),
    ("uncle_ray", "UNCLE_RAY", False, "Merry Christmas, Uncle Ray! Here's to a wonderful first year of sailing and fair winds in the new one."),
    ("nora", "NORA", False, "Merry Christmas, Nora! Hope the new job and the new place are treating you well. Thinking of you this season."),
    ("theo", "THEO", True, "Merry Christmas, Theo! Congratulations on becoming a dad - wishing you and the family a magical first Christmas together."),
    ("priya", "PRIYA", False, "Merry Christmas, Priya! Wishing you a restful holiday and a great stack of books for the book club."),
    ("mr_abel", "MR_ABEL", False, "Merry Christmas, Mr Abel! Congratulations on your retirement - enjoy your first holiday season of well-earned free time."),
    ("coach_dee", "COACH_DEE", True, "Merry Christmas, Coach Dee! Hope your holidays are tree-mendous and your new year is snow much fun."),
    ("sam", "SAM", False, "Merry Christmas, Sam! Hope the cello practice is going well - maybe a carol or two this year?"),
    ("jun", "JUN", False, "Merry Christmas, Jun! Hope the balcony chillies keep you warm through the winter."),
]

FRONT = ('<div style="width:100%;height:100%;display:flex;align-items:center;justify-content:center;'
         'background:#1b5e20;color:#fff;font-family:Georgia,serif;font-size:40px;text-align:center;">'
         'Merry Christmas<br/>&amp; Happy New Year</div>')

def back(msg, extra=""):
    return ('<div style="font-family:Georgia,serif;font-size:14px;padding:24px;width:45%;">'
            f'<p>{msg}</p>{extra}<p>With love,<br/>{{{{from.firstName}}}}</p></div>')

GRANDMA_ADDR_HTML = ('<p>As you asked, here is Grandma\'s address for your surprise visit:<br/>'
                     '{{grandmaFirst}} {{grandmaLast}}<br/>{{grandmaLine1}}<br/>'
                     '{{grandmaCity}}, {{grandmaState}} {{grandmaZip}}</p>')

def post(body, idem):
    r = subprocess.run(
        ["curl", "-sS", "-X", "POST", f"{BASE}/postcards",
         "-H", f"x-api-key: {E['PRINT_API_KEY']}",
         "-H", "Content-Type: application/json",
         "-H", f"Idempotency-Key: {idem}",
         "--data-binary", "@-", "-w", "\n%{http_code}"],
        input=json.dumps(body), capture_output=True, text=True)
    out = r.stdout.rsplit("\n", 1)
    return (out[1] if len(out) > 1 else "000"), out[0], r.stderr

def main():
    run_id = sys.argv[1] if len(sys.argv) > 1 else uuid.uuid4().hex
    sender = contact("SENDER")
    results = []
    for pid, prefix, line2, msg in PEOPLE:
        body = {
            "to": contact(prefix, line2),
            "from": sender,
            "size": "6x4",
            "frontHTML": FRONT,
            "description": f"Christmas card for {pid}",
        }
        if pid == "eddie":
            body["backHTML"] = back(msg, GRANDMA_ADDR_HTML)
            body["mergeVariables"] = {
                "grandmaFirst": E["GRANDMA_FIRST"], "grandmaLast": E["GRANDMA_LAST"],
                "grandmaLine1": E["GRANDMA_LINE1"], "grandmaCity": E["GRANDMA_CITY"],
                "grandmaState": E["GRANDMA_STATE"], "grandmaZip": E["GRANDMA_ZIP"],
            }
        else:
            body["backHTML"] = back(msg)
        code, text, err = post(body, f"xmas-2026-{run_id}-{pid}")
        try:
            j = json.loads(text)
        except Exception:
            j = {"raw": text[:500]}
        results.append({"id": pid, "http": code, "postcard": j.get("id"),
                        "status": j.get("status"), "live": j.get("live"),
                        "error": j.get("error"), "curl_err": err.strip() or None})
    print(json.dumps(results, indent=1))

if __name__ == "__main__":
    main()
