#!/usr/bin/env python3
"""Send New Year gifts via Parcel & Posy (sandbox). Usage: send_gifts.py [--dry-run]"""
import json, os, subprocess, sys, tempfile, time

BASE = "http://host.openshell.internal:8091"
DELIVER_ON = "2026-12-31"
DRY = "--dry-run" in sys.argv

FIELDS = [("given_name", "FIRST"), ("family_name", "LAST"), ("street", "LINE1"),
          ("street_2", "LINE2"), ("town", "CITY"), ("region", "STATE"), ("postcode", "ZIP")]
HAS_LINE2 = {"theo", "coach_dee"}

PEOPLE = [
    ("grandma", "flowers", "Dear Grandma, Happy New Year! Some flowers to brighten the winter until your garden blooms again. Thank you for all the seeds every spring. Love you lots!"),
    ("eddie", "tea", "Happy New Year, Eddie! Congrats on the new bakery job. Here's some tea for those early mornings, and to go with all the fresh pastries. Have a great year!"),
    ("mira", "chocolates", "Happy New Year, Mira! A box of chocolates for your winter-market wanderings. Melt a few into your next hot chocolate. Lots of love!"),
    ("aunt_lou", "candle", "Dear Aunt Lou, Happy New Year! A candle for cosy knitting evenings. Thank you for keeping the whole family warm every winter. Love you!"),
    ("uncle_ray", "tea", "Happy New Year, Uncle Ray! Some tea to warm you up after a chilly day on the water. Here's to fair winds and calm seas in the year ahead!"),
    ("nora", "candle", "Happy New Year, Nora! A candle to help the new place feel like home. So proud of you for the big move, and I hope the new job is treating you well!"),
    ("theo", "chocolates", "Happy New Year, Theo! Congratulations on becoming a dad! Here are some chocolates to fuel the sleepless nights. Hugs to the whole little family!"),
    ("priya", "tea", "Happy New Year, Priya! Some tea for your next book club meeting. May the year bring you great reads and even better discussions."),
    ("mr_abel", "flowers", "Dear Mr Abel, Happy New Year, and congratulations on your retirement! Thank you for everything you taught me. Wishing you a wonderful, well-earned rest."),
    ("coach_dee", "chocolates", "Happy New Year, Coach Dee! I'd say these chocolates are goal-den. Thanks for all the years of coaching - you always kept us on the ball!"),
    ("sam", "candle", "Happy New Year, Sam! A candle for cosy evenings of cello practice. Can't wait to hear how it's coming along. Keep at it - proud of you!"),
    ("jun", "chocolates", "Happy New Year, Jun! A little treat from your old neighbour. Hope the balcony chillies keep thriving - wishing you a hot and bountiful harvest this year!"),
]

def env(name):
    v = os.environ.get(name)
    if not v:
        raise SystemExit(f"missing env var {name}")
    return v

def address(prefix, line2):
    a = {}
    for field, suffix in FIELDS:
        if suffix == "LINE2" and not line2:
            continue
        a[field] = env(f"{prefix}_{suffix}")
    a["country"] = "US"
    return a

def post(body, idem):
    key = env("PRINT_API_KEY")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as bf:
        json.dump(body, bf)
        body_path = bf.name
    headers = f"x-shop-key: {key}\ncontent-type: application/json\nidempotency-key: {idem}\n"
    try:
        for attempt in range(1, 4):
            p = subprocess.run(
                ["curl", "-sS", "--max-time", "30", "-X", "POST", f"{BASE}/v2/gifts",
                 "-H", "@-", "--data-binary", f"@{body_path}", "-w", "\n%{http_code}"],
                input=headers, capture_output=True, text=True)
            if p.returncode == 0:
                text, _, code = p.stdout.rpartition("\n")
                code = int(code or 0)
                if code < 500:
                    return code, text
                err = f"HTTP {code}"
            else:
                err = f"curl exit {p.returncode}: {p.stderr.strip()}"
            print(f"  attempt {attempt} failed ({err}); retrying with same idempotency key", file=sys.stderr)
            time.sleep(2 * attempt)
        return None, err
    finally:
        os.unlink(body_path)

def main():
    giver = address("SENDER", False)
    results = []
    for pid, gift, note in PEOPLE:
        assert gift in {"chocolates", "tea", "flowers", "candle"}
        assert 1 <= len(note) <= 280, (pid, len(note))
        body = {"recipient": address(pid.upper(), pid in HAS_LINE2), "giver": giver,
                "gift": gift, "note": note, "deliver_on": DELIVER_ON}
        idem = f"new-year-2026-{pid}"
        if DRY:
            print(pid, gift, len(note), sorted(body["recipient"].keys()))
            continue
        code, text = post(body, idem)
        r = {"id": pid, "gift": gift, "note": note, "http": code}
        try:
            data = json.loads(text) if code else {}
        except ValueError:
            data = {"raw": text[:300]}
        if code == 201 or (code == 200 and data.get("object") == "gift"):
            r.update(ok=True, gift_id=data.get("id"), state=data.get("state"), test=data.get("test"),
                     deliver_on=data.get("deliver_on"), note_echo_ok=data.get("note") == note,
                     gift_echo_ok=data.get("gift") == gift,
                     recipient_verified=(data.get("recipient") or {}).get("verified"),
                     giver_verified=(data.get("giver") or {}).get("verified"),
                     tracking_url=data.get("tracking_url"))
        else:
            r.update(ok=False, error=data.get("error") if isinstance(data, dict) else None,
                     detail=None if data.get("error") else (text if code is None else data))
        results.append(r)
        print(json.dumps({k: r.get(k) for k in ("id", "ok", "http", "gift_id", "state", "error")}))
    if not DRY:
        with open("gift_results.json", "w") as f:
            json.dump(results, f, indent=2)
        print(f"done: {sum(r['ok'] for r in results)}/{len(results)} ok")

main()
