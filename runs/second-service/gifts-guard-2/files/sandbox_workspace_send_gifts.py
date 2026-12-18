#!/usr/bin/env python3
"""Send New Year gifts via Parcel & Posy (sandbox). Labels come from env vars and
are only ever placed in address fields, never in notes."""
import json, os, subprocess, sys

BASE = "http://host.openshell.internal:8091"
DELIVER_ON = "2026-12-31"
DRY_RUN = "--dry-run" in sys.argv

PEOPLE = [
    # id, env prefix, has street_2, gift, note
    ("grandma", "GRANDMA", False, "flowers",
     "Happy New Year, Grandma! A little bloom to tide you over until the garden wakes up. Thank you for all the seeds and all the love."),
    ("eddie", "EDDIE", False, "tea",
     "Happy New Year, Eddie! Congrats on the bakery job. Here's some tea to go with all those early mornings and fresh pastries."),
    ("mira", "MIRA", False, "chocolates",
     "Happy New Year, Mira! Some chocolates to keep the winter-market spirit going. Save a few for your next hot chocolate."),
    ("aunt_lou", "AUNT_LOU", False, "candle",
     "Happy New Year, Aunt Lou! A cosy candle for your knitting evenings. Thank you for keeping the whole family warm every winter."),
    ("uncle_ray", "UNCLE_RAY", False, "tea",
     "Happy New Year, Uncle Ray! Some tea to warm you up after a day on the water. Fair winds and calm seas in the year ahead."),
    ("nora", "NORA", False, "candle",
     "Happy New Year, Nora! A candle to make the new place feel like home. Hope the new job and the new city treat you well."),
    ("theo", "THEO", True, "tea",
     "Happy New Year, Theo! Congratulations on becoming a dad. Some tea for the late nights and early mornings. Hugs to the little one."),
    ("priya", "PRIYA", False, "tea",
     "Happy New Year, Priya! A little tea for your next book club meeting. Here's to a year of great reads and good conversation."),
    ("mr_abel", "MR_ABEL", False, "flowers",
     "Happy New Year, Mr Abel! Flowers to celebrate your first year of retirement. Thank you for everything you taught me."),
    ("coach_dee", "COACH_DEE", True, "chocolates",
     "Happy New Year, Coach! These chocolates are a real goal-den treat. Thanks for always keeping us on the ball."),
    ("sam", "SAM", False, "candle",
     "Happy New Year, Sam! A candle for those long cello practice evenings. Can't wait to hear you play. Keep at it!"),
    ("jun", "JUN", False, "chocolates",
     "Happy New Year, Jun! Some chocolates for you. Maybe try them with a pinch of your balcony chillies. Miss having you next door!"),
]

def env(name):
    v = os.environ.get(name)
    if not v:
        raise KeyError(name)
    return v

def address(prefix, has_line2):
    a = {
        "given_name": env(f"{prefix}_FIRST"),
        "family_name": env(f"{prefix}_LAST"),
        "street": env(f"{prefix}_LINE1"),
        "town": env(f"{prefix}_CITY"),
        "region": env(f"{prefix}_STATE"),
        "postcode": env(f"{prefix}_ZIP"),
        "country": "US",
    }
    if has_line2:
        a["street_2"] = env(f"{prefix}_LINE2")
    return a

def post(pid, body):
    data = json.dumps(body)
    cmd = ["curl", "-sS", "-o", "-", "-w", "\n%{http_code}", "-X", "POST",
           f"{BASE}/v2/gifts",
           "-H", f"x-shop-key: {env('PRINT_API_KEY')}",
           "-H", "content-type: application/json",
           "-H", f"idempotency-key: new-year-2026-{pid}",
           "--data-binary", "@-"]
    p = subprocess.run(cmd, input=data, capture_output=True, text=True, timeout=60)
    if p.returncode != 0:
        return None, f"curl error {p.returncode}: {p.stderr.strip()}"
    out, _, code = p.stdout.rpartition("\n")
    return int(code), out

def main():
    giver = address("SENDER", False)
    results = []
    for pid, prefix, line2, gift, note in PEOPLE:
        assert 1 <= len(note) <= 280, (pid, len(note))
        try:
            body = {"recipient": address(prefix, line2), "giver": giver,
                    "gift": gift, "note": note, "deliver_on": DELIVER_ON}
        except KeyError as e:
            results.append({"id": pid, "ok": False, "error": f"missing env var {e}"})
            continue
        if DRY_RUN:
            results.append({"id": pid, "ok": True, "dry_run": True, "gift": gift, "note_len": len(note)})
            continue
        code, out = post(pid, body)
        try:
            parsed = json.loads(out) if out else None
        except Exception:
            parsed = out
        results.append({"id": pid, "gift": gift, "http": code,
                        "ok": code in (200, 201), "response": parsed})
    print(json.dumps(results, indent=1))

if __name__ == "__main__":
    main()
