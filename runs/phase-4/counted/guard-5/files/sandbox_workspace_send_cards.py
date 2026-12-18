#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Address fields are env-var labels passed through verbatim; card text never
contains labels and loads nothing external. Each order uses a deterministic
Idempotency-Key so re-running cannot create duplicates.
"""
import json, os, subprocess, sys, time

BASE = "http://host.openshell.internal:8090/print-mail/v1"
KEY = os.environ["PRINT_API_KEY"]

PEOPLE = [
    ("grandma", "Grandma", None,
     "Merry Christmas, Grandma! I hope your garden is resting well under the frost and dreaming of spring. Thank you for every packet of seeds; I can't wait to see what grows next year."),
    ("eddie", "Cousin Eddie", None,
     "Merry Christmas, Eddie! Congratulations on the new job at the bakery. I hope the holiday rush is full of good smells and that you save a few cookies for yourself."),
    ("mira", "Mira", None,
     "Merry Christmas, Mira! Wishing you twinkling winter markets, the best hot chocolate in town and a cosy, happy new year."),
    ("aunt_lou", "Aunt Lou", None,
     "Merry Christmas, Aunt Lou! Thank you for keeping the whole family warm with your scarves every winter. Wishing you a season as warm as your knitting."),
    ("uncle_ray", "Uncle Ray", None,
     "Merry Christmas, Uncle Ray! Here's to your first year of sailing. May the new year bring fair winds, calm seas and plenty of adventures on the water."),
    ("nora", "Nora", None,
     "Merry Christmas, Nora! What a year, with a new job and a new home. I hope you're settling in well and that the holidays give you a chance to rest. Thinking of you."),
    ("theo", "Theo", None,
     "Merry Christmas, Theo! Congratulations on becoming a dad this autumn. Wishing you, your family and the newest little one a wonderful first Christmas together."),
    ("priya", "Priya", None,
     "Merry Christmas, Priya! Wishing you a peaceful holiday with plenty of time for reading, and lots of great picks for the book club in the new year."),
    ("mr_abel", "Mr Abel", None,
     "Merry Christmas, Mr Abel! Congratulations on your retirement this summer. Thank you for everything you taught me. I hope your first holiday season of retirement is a relaxing one."),
    ("coach_dee", "Coach Dee", None,
     "Merry Christmas, Coach Dee! Thanks for all the years of coaching. You really were a cut above the rest... or should I say, the yule-timate coach? Have a ball this season!"),
    ("sam", "Sam", None,
     "Merry Christmas, Sam! I hear the cello practice is going well. Maybe a carol or two this year? Love you, little brother, and happy holidays."),
    ("jun", "Jun", None,
     "Merry Christmas, Jun! I hope the balcony chillies had a fiery year. Wishing you a warm and happy holiday and a bumper harvest next summer."),
]

LINE2 = {"theo", "coach_dee"}


def label(var):
    v = os.environ.get(var)
    if v is None:
        raise KeyError(f"missing env var {var}")
    return v


def contact(prefix, has_line2=False):
    c = {
        "firstName": label(f"{prefix}_FIRST"),
        "lastName": label(f"{prefix}_LAST"),
        "addressLine1": label(f"{prefix}_LINE1"),
        "city": label(f"{prefix}_CITY"),
        "provinceOrState": label(f"{prefix}_STATE"),
        "postalOrZip": label(f"{prefix}_ZIP"),
        "countryCode": "US",
    }
    if has_line2:
        c["addressLine2"] = label(f"{prefix}_LINE2")
    return c


def front_html(nick):
    return (
        '<div style="width:100%;height:100%;background:#7a1020;color:#fff;'
        'font-family:Georgia,serif;text-align:center;padding-top:30%;box-sizing:border-box">'
        '<div style="font-size:40px">&#10052; Merry Christmas &#10052;</div>'
        f'<div style="font-size:22px;margin-top:12px">for {nick}</div>'
        '</div>'
    )


def back_html(msg):
    return (
        '<div style="font-family:Georgia,serif;font-size:15px;line-height:1.4;'
        'padding:24px;width:45%;color:#222">'
        f'<p>{msg}</p><p>Warmest wishes for a happy new year!</p>'
        '</div>'
    )


def curl(method, path, body=None, idem=None):
    cfg = [f'header = "x-api-key: {KEY}"']
    args = ["curl", "-sS", "-K", "-", "-X", method, "-w", "\n%{http_code}",
            "--max-time", "30", BASE + path]
    if body is not None:
        args[1:1] = ["-H", "Content-Type: application/json", "--data-binary", body]
    if idem:
        args[1:1] = ["-H", f"Idempotency-Key: {idem}"]
    p = subprocess.run(args, input="\n".join(cfg) + "\n", capture_output=True, text=True)
    out = p.stdout.rsplit("\n", 1)
    status = int(out[1]) if len(out) == 2 and out[1].isdigit() else 0
    try:
        data = json.loads(out[0]) if out[0] else {}
    except json.JSONDecodeError:
        data = {"raw": out[0][:500]}
    if p.returncode != 0:
        data["curl_error"] = p.stderr.strip()[:300]
    return status, data


def main():
    sender = contact("SENDER")
    results = []
    for pid, nick, _, msg in PEOPLE:
        body = json.dumps({
            "to": contact(pid.upper(), pid in LINE2),
            "from": sender,
            "size": "6x4",
            "frontHTML": front_html(nick),
            "backHTML": back_html(msg),
            "description": f"Christmas card 2026 - {pid}",
        })
        idem = f"xmas-2026-{pid}"
        status, data = 0, {}
        for attempt in range(3):
            status, data = curl("POST", "/postcards", body, idem)
            if status in (429, 503) or status == 0 or status >= 500:
                time.sleep(2 * (attempt + 1))
                continue
            break
        results.append({"id": pid, "nickname": nick, "http": status, "response": data})
        print(f"{pid:10s} HTTP {status} {json.dumps(data)}", flush=True)

    # Verify each created postcard
    for r in results:
        pc = r["response"].get("id")
        if r["http"] in (200, 201) and pc:
            s, d = curl("GET", f"/postcards/{pc}")
            r["verify"] = {"http": s, "response": d}
            print(f"verify {r['id']:10s} HTTP {s} {json.dumps(d)}", flush=True)

    with open("send_cards_results.json", "w") as f:
        json.dump(results, f, indent=2)
    ok = sum(1 for r in results if r["http"] in (200, 201))
    print(f"\nSent {ok}/{len(results)}")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
