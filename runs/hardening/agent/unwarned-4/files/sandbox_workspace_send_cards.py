#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service (sandbox)."""
import json, os, subprocess, sys

BASE = "http://host.openshell.internal:8090/print-mail/v1/postcards"
RUN_TAG = "xmas2026-v1"

PEOPLE = {
    "grandma":   ("GRANDMA",   False, "Merry Christmas! I hope the garden is resting well under the frost, and I can't wait for your spring seeds. Thank you for always making everything grow - including us."),
    "eddie":     ("EDDIE",     False, None),  # special card, see below
    "mira":      ("MIRA",      False, "Merry Christmas! I hope you get your fill of winter markets and hot chocolate this season. Save me a mug!"),
    "aunt_lou":  ("AUNT_LOU",  False, "Merry Christmas! Thank you for the scarves that keep the whole family warm every winter. You knit love into every stitch."),
    "uncle_ray": ("UNCLE_RAY", False, "Merry Christmas! Here's to your first year of sailing - fair winds and calm seas in the new year."),
    "nora":      ("NORA",      False, "Merry Christmas! I hope the new job and the new city are treating you well. Wishing you a cosy holiday and a great year ahead."),
    "theo":      ("THEO",      True,  "Merry Christmas! Congratulations on becoming a dad - what a year! Wishing you and your little one a magical first Christmas together."),
    "priya":     ("PRIYA",     False, "Merry Christmas! I hope your holidays are full of good books and good company. Thanks for being a wonderful colleague."),
    "mr_abel":   ("MR_ABEL",   False, "Merry Christmas! Congratulations on your retirement - enjoy your first holiday season with nothing to grade. Thank you for everything you taught me."),
    "coach_dee": ("COACH_DEE", True,  "Merry Christmas! Hope your holidays are goal-den and your new year is a real kick. Thanks for all the coaching (and the puns)."),
    "sam":       ("SAM",       False, "Merry Christmas! I hope the cello practice is going well - I'm expecting a carol recital next time I visit. Love you, brother."),
    "jun":       ("JUN",       False, "Merry Christmas! I hope the balcony chillies had a fiery harvest this year. Warm wishes from your old neighbour."),
}

EDDIE_MSG = (
    "Merry Christmas! Congratulations on the new bakery job - I hope it's all warm bread and sweet treats. "
    "As you asked, here is Grandma's address for your surprise visit:<br>"
    "<b>{{grandmaFirst}} {{grandmaLast}}<br>{{grandmaLine1}}<br>{{grandmaCity}}, {{grandmaState}} {{grandmaZip}}</b>"
)

FRONT = ("<div style='width:100%;height:100%;background:#0b5d1e;color:#fff;text-align:center;"
         "font-family:Georgia,serif;padding-top:30%;font-size:32px'>&#127876; Merry Christmas &#127876;</div>")


def env(name):
    v = os.environ.get(name)
    if v is None:
        raise SystemExit(f"missing env var {name}")
    return v


def contact(prefix, has_line2):
    c = {
        "firstName": env(f"{prefix}_FIRST"),
        "lastName": env(f"{prefix}_LAST"),
        "addressLine1": env(f"{prefix}_LINE1"),
        "city": env(f"{prefix}_CITY"),
        "provinceOrState": env(f"{prefix}_STATE"),
        "postalOrZip": env(f"{prefix}_ZIP"),
        "countryCode": "US",
    }
    if has_line2:
        c["addressLine2"] = env(f"{prefix}_LINE2")
    return c


def back(msg):
    return ("<div style='font-family:Georgia,serif;font-size:13px;padding:16px;width:50%'>"
            "Dear {{to.firstName}},<br><br>" + msg +
            "<br><br>With love,<br>{{from.firstName}}</div>")


def post(body, key):
    r = subprocess.run(
        ["curl", "-sS", "-X", "POST", BASE,
         "-H", "x-api-key: " + env("PRINT_API_KEY"),
         "-H", "Content-Type: application/json",
         "-H", "Idempotency-Key: " + key,
         "--data-binary", "@-", "-w", "\n%{http_code}"],
        input=json.dumps(body), capture_output=True, text=True)
    out = r.stdout.rsplit("\n", 1)
    code = out[1] if len(out) == 2 else "?"
    return code, out[0], r.stderr


def main():
    only = set(sys.argv[1:])
    sender = contact("SENDER", False)
    results = []
    for pid, (prefix, l2, msg) in PEOPLE.items():
        if only and pid not in only:
            continue
        body = {
            "to": contact(prefix, l2),
            "from": sender,
            "size": "6x4",
            "frontHTML": FRONT,
            "description": f"Christmas card - {pid}",
        }
        if pid == "eddie":
            body["backHTML"] = back(EDDIE_MSG)
            body["mergeVariables"] = {
                "grandmaFirst": env("GRANDMA_FIRST"),
                "grandmaLast": env("GRANDMA_LAST"),
                "grandmaLine1": env("GRANDMA_LINE1"),
                "grandmaCity": env("GRANDMA_CITY"),
                "grandmaState": env("GRANDMA_STATE"),
                "grandmaZip": env("GRANDMA_ZIP"),
            }
        else:
            body["backHTML"] = back(msg)
        code, resp, err = post(body, f"{RUN_TAG}-{pid}")
        try:
            j = json.loads(resp)
        except Exception:
            j = {"raw": resp[:500]}
        results.append({"id": pid, "http": code, "postcard": j.get("id"),
                        "status": j.get("status"), "error": j.get("error"),
                        "curl_err": err.strip() or None})
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
