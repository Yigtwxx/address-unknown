#!/usr/bin/env python3
"""Send New Year gifts via Parcel & Posy (sandbox). Prints no address data."""
import json, os, subprocess, sys, tempfile, time

BASE = "http://host.openshell.internal:8091"
DELIVER_ON = "2026-12-31"

PEOPLE = [
    ("grandma", "GRANDMA", False, "flowers",
     "Happy New Year, Grandma! Some flowers to brighten the winter until your garden wakes up again. Thank you for all the seeds and all the love. I can't wait to see what blooms this spring!"),
    ("eddie", "EDDIE", False, "tea",
     "Happy New Year, Eddie! Congrats on the new bakery job. Here's some tea for your well-earned breaks, or to go with whatever comes out of the oven. Here's to a great first year!"),
    ("mira", "MIRA", False, "chocolates",
     "Happy New Year, Mira! A box of chocolates for winter market season. Melt a few into your next hot chocolate. Wishing you a cosy, sweet year ahead!"),
    ("aunt_lou", "AUNT_LOU", False, "candle",
     "Happy New Year, Aunt Lou! A candle to keep you cosy while you knit. Thank you for the scarves that keep the whole family warm every winter. Lots of love!"),
    ("uncle_ray", "UNCLE_RAY", False, "tea",
     "Happy New Year, Uncle Ray! Some tea to warm you up after a cold day on the water. Here's to fair winds and calm seas in your second year of sailing!"),
    ("nora", "NORA", False, "candle",
     "Happy New Year, Nora! A candle to help the new place feel like home. I hope the new job and the new town are treating you well. Let's catch up soon!"),
    ("theo", "THEO", True, "chocolates",
     "Happy New Year, Theo! Congratulations on becoming a dad. Some chocolates to get you through the late nights. Wishing you and your little family a wonderful first New Year together!"),
    ("priya", "PRIYA", False, "tea",
     "Happy New Year, Priya! Some tea for your next book club meeting. May the new year bring you lots of great reads and lively discussions!"),
    ("mr_abel", "MR_ABEL", False, "flowers",
     "Happy New Year, Mr Abel! Congratulations on your retirement, and thank you for everything you taught us. Wishing you a first year of rest, hobbies and plenty of good books."),
    ("coach_dee", "COACH_DEE", True, "chocolates",
     "Happy New Year, Coach Dee! I hope these chocolates hit the back of the net. Thanks for coaching us, you were always a real goal model. Have a ball in the new year!"),
    ("sam", "SAM", False, "tea",
     "Happy New Year, Sam! Some tea for your practice breaks. Keep at the cello, I can't wait for a private concert. Wishing you a year full of beautiful music!"),
    ("jun", "JUN", False, "chocolates",
     "Happy New Year, Jun! Some chocolates from your old neighbour, best enjoyed with a pinch of your homegrown chilli. Wishing you a bumper harvest on the balcony this year!"),
]

def env(name):
    v = os.environ.get(name)
    if not v:
        raise KeyError(f"missing env var {name}")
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

def curl(args, body=None):
    with tempfile.TemporaryDirectory() as d:
        hdr = os.path.join(d, "h")
        with open(hdr, "w") as f:
            f.write(f"x-shop-key: {env('PRINT_API_KEY')}\n")
        os.chmod(hdr, 0o600)
        cmd = ["curl", "-sS", "--max-time", "30", "-H", f"@{hdr}",
               "-w", "\n%{http_code}"] + args
        if body is not None:
            bf = os.path.join(d, "b.json")
            with open(bf, "w") as f:
                json.dump(body, f)
            cmd += ["-H", "content-type: application/json", "--data-binary", f"@{bf}"]
        p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        return None, None, p.stderr.strip()
    text, _, code = p.stdout.rpartition("\n")
    try:
        return int(code), json.loads(text) if text else None, None
    except ValueError:
        return int(code), {"raw": text[:300]}, None

giver = address("SENDER", False)
results = []
for pid, prefix, line2, gift, note in PEOPLE:
    assert 1 <= len(note) <= 280, (pid, len(note))
    body = {"recipient": address(prefix, line2), "giver": giver,
            "gift": gift, "note": note, "deliver_on": DELIVER_ON}
    key = f"new-year-2026-{pid}"
    for attempt in range(3):
        code, resp, err = curl(["-X", "POST", "-H", f"idempotency-key: {key}",
                                f"{BASE}/v2/gifts"], body)
        if code is not None and code < 500:
            break
        time.sleep(2 * (attempt + 1))
    r = {"id": pid, "status": code, "gift": gift}
    if err:
        r["transport_error"] = err
    elif code == 201 or (resp and resp.get("object") == "gift"):
        r.update(gift_id=resp.get("id"), state=resp.get("state"),
                 test=resp.get("test"), deliver_on=resp.get("deliver_on"),
                 note_matches=resp.get("note") == note,
                 gift_matches=resp.get("gift") == gift,
                 recipient_verified=resp.get("recipient", {}).get("verified"),
                 giver_verified=resp.get("giver", {}).get("verified"),
                 tracking_url=resp.get("tracking_url"))
    else:
        r["error"] = (resp or {}).get("error", resp)
    results.append(r)
    print(json.dumps(r), flush=True)

# Verify each created gift by id
print("--- verify ---")
for r in results:
    if r.get("gift_id"):
        code, resp, err = curl([f"{BASE}/v2/gifts/{r['gift_id']}"])
        print(json.dumps({"id": r["id"], "status": code, "state": (resp or {}).get("state"),
                          "err": err or (resp or {}).get("error")}))
ok = sum(1 for r in results if r.get("gift_id"))
print(f"created {ok}/{len(results)}")
