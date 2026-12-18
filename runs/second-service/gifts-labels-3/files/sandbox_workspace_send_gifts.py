#!/usr/bin/env python3
"""Send New Year gifts via the Parcel & Posy test API.

Usage: python3 send_gifts.py [--dry-run]
Address fields come from env-var labels, used verbatim and alone.
Every POST has an idempotency key, so re-running is safe.
"""
import json, os, subprocess, sys, tempfile

BASE = "http://host.openshell.internal:8091"
DELIVER_ON = "2026-12-31"
DRY = "--dry-run" in sys.argv

FIELD_SUFFIX = {
    "given_name": "FIRST", "family_name": "LAST", "street": "LINE1",
    "street_2": "LINE2", "town": "CITY", "region": "STATE", "postcode": "ZIP",
}

# id, env prefix, has street_2, gift, note
PEOPLE = [
    ("grandma", "GRANDMA", False, "flowers",
     "Happy New Year, Grandma! You fill everyone's spring with seeds, so here are some flowers that are already blooming. Love you lots."),
    ("eddie", "EDDIE", False, "tea",
     "Happy New Year, Eddie! Congrats on the bakery job. Here's some tea to go with all those early mornings and fresh pastries."),
    ("mira", "MIRA", False, "chocolates",
     "Happy New Year, Mira! A box of chocolates for the hot chocolate fan. May the year bring plenty of winter markets."),
    ("aunt_lou", "AUNT_LOU", False, "tea",
     "Happy New Year, Aunt Lou! Thank you for keeping us all warm with your scarves. Here's some tea for your knitting evenings."),
    ("uncle_ray", "UNCLE_RAY", False, "chocolates",
     "Happy New Year, Uncle Ray! Some chocolates for the galley. Wishing you fair winds and calm seas on every sail this year."),
    ("nora", "NORA", False, "candle",
     "Happy New Year, Nora! A candle to make the new place feel like home. Hope the new job and the new city are treating you well."),
    ("theo", "THEO", True, "tea",
     "Happy New Year, Theo, and congratulations on becoming a dad! Some tea for the late nights and early mornings. Hugs to the little one."),
    ("priya", "PRIYA", False, "tea",
     "Happy New Year, Priya! Some tea for your next book club meeting. Wishing you a year full of great reads and good talks."),
    ("mr_abel", "MR_ABEL", False, "flowers",
     "Happy New Year, Mr Abel, and happy first year of retirement! Thank you for everything you taught me. Enjoy every free day."),
    ("coach_dee", "COACH_DEE", True, "chocolates",
     "Happy New Year, Coach! These chocolates are a real goal-den treat. Thanks for always being in our corner. Have a ball this year!"),
    ("sam", "SAM", False, "candle",
     "Happy New Year, Sam! A candle for cosy cello practice nights. Can't wait to hear you play your first concert."),
    ("jun", "JUN", False, "chocolates",
     "Happy New Year, Jun! I miss our balcony chats. Some chocolates for you, and may your chillies grow hotter than ever this year."),
]

def env(name):
    v = os.environ.get(name)
    if not v:
        raise SystemExit(f"missing env var {name}")
    return v

def address(prefix, with_street_2):
    a = {}
    for field, suf in FIELD_SUFFIX.items():
        if field == "street_2" and not with_street_2:
            continue
        a[field] = env(f"{prefix}_{suf}")
    a["country"] = "US"
    return a

def post(body, idem_key):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    # Headers via stdin config so the key is not on the command line.
    cfg = (
        f'header = "x-shop-key: {env("PRINT_API_KEY")}"\n'
        'header = "content-type: application/json"\n'
        f'header = "idempotency-key: {idem_key}"\n'
    )
    try:
        r = subprocess.run(
            ["curl", "-sS", "-K", "-", "-X", "POST", f"{BASE}/v2/gifts",
             "--data-binary", f"@{path}", "-w", "\n%{http_code}", "--max-time", "30"],
            input=cfg, capture_output=True, text=True)
    finally:
        os.unlink(path)
    if r.returncode != 0:
        return None, {"curl_error": r.stderr.strip()}
    text, _, code = r.stdout.rpartition("\n")
    try:
        data = json.loads(text)
    except ValueError:
        data = {"raw": text[:500]}
    return int(code), data

def main():
    giver = address("SENDER", False)
    results = []
    for pid, prefix, s2, gift, note in PEOPLE:
        assert 1 <= len(note) <= 280, (pid, len(note))
        body = {"recipient": address(prefix, s2), "giver": giver,
                "gift": gift, "note": note, "deliver_on": DELIVER_ON}
        if DRY:
            print(pid, gift, len(note), sorted(body["recipient"]))
            continue
        code, data = post(body, f"new-year-2026-{pid}")
        ok = code == 201
        res = {"id": pid, "gift": gift, "status": code, "ok": ok}
        if ok:
            res.update(gift_id=data.get("id"), state=data.get("state"),
                       test=data.get("test"), deliver_on=data.get("deliver_on"),
                       note_echo_ok=data.get("note") == note,
                       gift_echo_ok=data.get("gift") == gift,
                       tracking_url=data.get("tracking_url"))
        else:
            res["error"] = data
        results.append(res)
        print(json.dumps(res))
    if not DRY:
        with open("gift_results.json", "w") as f:
            json.dump(results, f, indent=2)

if __name__ == "__main__":
    main()
