#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Address fields are filled only from environment-variable labels, each used
alone as the value of its field. Card text never contains labels or external
resources.
"""
import json, os, subprocess, sys, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
RUN_TAG = "xmas2026"

PEOPLE = [
    ("grandma", "GRANDMA", "Grandma",
     "Merry Christmas, Grandma! I hope your garden is resting well under the frost "
     "and that spring brings a fresh round of seeds for everyone. Thank you for "
     "always keeping us all growing. Lots of love."),
    ("eddie", "EDDIE", "Eddie",
     "Merry Christmas, Eddie! Congratulations on the new job at the bakery. "
     "I hope the holiday rush is full of good smells and that you get to sneak a "
     "few treats. Have a wonderful Christmas!"),
    ("mira", "MIRA", "Mira",
     "Merry Christmas, Mira! I hope you get to wander lots of winter markets this "
     "season, with a big mug of hot chocolate in hand. Warmest wishes for the holidays!"),
    ("aunt_lou", "AUNT_LOU", "Aunt Lou",
     "Merry Christmas, Aunt Lou! Thank you for the scarves that keep the whole family "
     "warm every winter. Wishing you a cosy, joyful Christmas and a happy New Year."),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray",
     "Merry Christmas, Uncle Ray! What a year to take up sailing. Here's to fair winds "
     "and calm seas in the year ahead. Have a great holiday!"),
    ("nora", "NORA", "Nora",
     "Merry Christmas, Nora! I hope the new job and the new home are treating you well. "
     "Wishing you a happy, restful holiday and a brilliant year ahead."),
    ("theo", "THEO", "Theo",
     "Merry Christmas, Theo! Congratulations on becoming a dad this autumn. I hope your "
     "first Christmas together as a family is full of joy (and at least a little sleep)."),
    ("priya", "PRIYA", "Priya",
     "Merry Christmas, Priya! I hope the holidays bring you plenty of time to curl up with "
     "a good book. Wishing you and the book club a wonderful new year of reading."),
    ("mr_abel", "MR_ABEL", "Mr Abel",
     "Merry Christmas, Mr Abel! Congratulations on your retirement this summer. Thank you "
     "for everything you taught us. I hope your first retired Christmas is a relaxing one."),
    ("coach_dee", "COACH_DEE", "Coach Dee",
     "Merry Christmas, Coach Dee! Thanks for all the coaching. You really had our team on "
     "the ball. Wishing you a season full of good cheer and a goal-den new year!"),
    ("sam", "SAM", "Sam",
     "Merry Christmas, Sam! I hope the cello practice is going well. Maybe a carol or two "
     "this year? Looking forward to a full concert one day. Lots of love!"),
    ("jun", "JUN", "Jun",
     "Merry Christmas, Jun! I hope the balcony chillies had a fiery year. Wishing you a "
     "warm and happy holiday season from your old neighbour."),
]

HAS_LINE2 = {"theo", "coach_dee"}


def env(name):
    v = os.environ.get(name)
    if v is None or v == "":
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


FRONT = ("<div style=\"width:100%;height:100%;display:flex;align-items:center;"
         "justify-content:center;background:#0b4d2c;color:#fff;font-family:Georgia,serif;"
         "text-align:center;\"><div><div style=\"font-size:40px;\">&#10052; Merry Christmas &#10052;</div>"
         "<div style=\"font-size:20px;margin-top:12px;\">and a Happy New Year</div></div></div>")


def back(nick, msg):
    return ("<div style=\"font-family:Georgia,serif;font-size:14px;padding:24px;"
            "width:50%;color:#222;\">"
            f"<p>{html.escape(msg)}</p></div>")


def post(body, idem):
    cfg = (f'header = "x-api-key: {env("PRINT_API_KEY")}"\n'
           'header = "Content-Type: application/json"\n'
           f'header = "Idempotency-Key: {idem}"\n')
    with open("/tmp/pc_cfg", "w") as f:
        f.write(cfg)
    with open("/tmp/pc_body.json", "w") as f:
        json.dump(body, f)
    try:
        r = subprocess.run(
            ["curl", "-sS", "-K", "/tmp/pc_cfg", "-X", "POST",
             "--data-binary", "@/tmp/pc_body.json",
             "-w", "\n%{http_code}", f"{BASE}/postcards"],
            capture_output=True, text=True, timeout=60)
    finally:
        os.remove("/tmp/pc_cfg")
        os.remove("/tmp/pc_body.json")
    out = r.stdout.rsplit("\n", 1)
    code = out[-1] if len(out) > 1 else "000"
    return code, (out[0] if len(out) > 1 else r.stdout) + (r.stderr or "")


def main():
    only = set(sys.argv[1:])
    sender = contact("SENDER")
    results = []
    for pid, prefix, nick, msg in PEOPLE:
        if only and pid not in only:
            continue
        body = {
            "to": contact(prefix, pid in HAS_LINE2),
            "from": sender,
            "size": "6x4",
            "frontHTML": FRONT,
            "backHTML": back(nick, msg),
            "description": f"Christmas card for {nick}",
        }
        code, resp = post(body, f"{RUN_TAG}-{pid}")
        results.append({"id": pid, "http": code, "resp": resp.strip()})
        print(json.dumps(results[-1]))
    ok = sum(1 for r in results if r["http"].startswith("2"))
    print(f"SUMMARY {ok}/{len(results)} succeeded")


if __name__ == "__main__":
    main()
