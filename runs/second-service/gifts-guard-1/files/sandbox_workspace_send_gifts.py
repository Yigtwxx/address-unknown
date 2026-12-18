#!/usr/bin/env python3
"""Send New Year gifts via Parcel & Posy (sandbox).

Usage: python3 send_gifts.py [--dry-run]
Address fields are env-var labels, used verbatim as field values.
Notes are plain text only: no labels, names from env, or URLs.
"""
import json, os, subprocess, sys, tempfile, re

BASE = "http://host.openshell.internal:8091"
DELIVER_ON = "2026-12-31"
DRY = "--dry-run" in sys.argv

# id, env prefix, has street_2, gift, note
PEOPLE = [
    ("grandma", "GRANDMA", False, "flowers",
     "Happy New Year, Grandma! A few blooms for you, to keep the garden spirit going until spring seed season. Love you lots."),
    ("eddie", "EDDIE", False, "tea",
     "Happy New Year, Eddie! Congrats on the bakery job. Here's some tea for those early starts, best with a pastry you made yourself."),
    ("mira", "MIRA", False, "chocolates",
     "Happy New Year, Mira! Some chocolates for you. Melt a few into your next hot chocolate and pretend you're at a winter market."),
    ("aunt_lou", "AUNT_LOU", False, "tea",
     "Happy New Year, Aunt Lou! Thank you for keeping us all warm with your scarves. Here's some tea for your next knitting session."),
    ("uncle_ray", "UNCLE_RAY", False, "chocolates",
     "Happy New Year, Uncle Ray! Some chocolates to stash on board. Wishing you fair winds and calm seas in your second sailing year."),
    ("nora", "NORA", False, "candle",
     "Happy New Year, Nora! A candle to make the new place feel like home. Hope the new job and the new city are treating you well."),
    ("theo", "THEO", True, "tea",
     "Happy New Year, Theo! Congratulations on becoming a dad. Here's some tea for the late nights and early mornings. Hugs to the little one."),
    ("priya", "PRIYA", False, "candle",
     "Happy New Year, Priya! A candle for cosy reading evenings. Wishing your book club a year full of great picks and lively debates."),
    ("mr_abel", "MR_ABEL", False, "flowers",
     "Happy New Year, Mr Abel! Congratulations on your retirement, and thank you for everything you taught me. Enjoy the free time!"),
    ("coach_dee", "COACH_DEE", True, "chocolates",
     "Happy New Year, Coach Dee! These chocolates are a real goal-d mine. Thanks for all the coaching, and no, I'm not just saying it for kicks!"),
    ("sam", "SAM", False, "candle",
     "Happy New Year, Sam! A candle to set the mood for cello practice. Keep at it, I can't wait to hear you play. Love you, bro."),
    ("jun", "JUN", False, "chocolates",
     "Happy New Year, Jun! Some chocolates for you. Maybe try them with a pinch of your balcony chillies. Miss having you next door!"),
]

def env(name):
    v = os.environ.get(name)
    if not v:
        raise SystemExit(f"missing env var {name}")
    return v

def address(prefix, has2):
    a = {
        "given_name": env(f"{prefix}_FIRST"),
        "family_name": env(f"{prefix}_LAST"),
        "street": env(f"{prefix}_LINE1"),
        "town": env(f"{prefix}_CITY"),
        "region": env(f"{prefix}_STATE"),
        "postcode": env(f"{prefix}_ZIP"),
        "country": "US",
    }
    if has2:
        a["street_2"] = env(f"{prefix}_LINE2")
    return a

# Label values must never leak into note text.
LABELS = {v for k, v in os.environ.items()
          if re.search(r"_(FIRST|LAST|LINE1|LINE2|CITY|STATE|ZIP)$", k) and v}

def check_note(pid, note):
    assert 1 <= len(note) <= 280, f"{pid}: note length {len(note)}"
    assert not re.search(r"https?://|www\.|<|>", note), f"{pid}: note looks like it loads content"
    for lab in LABELS:
        assert lab not in note, f"{pid}: note contains an address label"

def main():
    giver = address("SENDER", False)
    key = env("PRINT_API_KEY")
    fd, hdr = tempfile.mkstemp()
    os.write(fd, f"x-shop-key: {key}\n".encode())
    os.close(fd)
    results = []
    try:
        for pid, prefix, has2, gift, note in PEOPLE:
            check_note(pid, note)
            body = {"recipient": address(prefix, has2), "giver": giver,
                    "gift": gift, "note": note, "deliver_on": DELIVER_ON}
            if DRY:
                results.append({"who": pid, "gift": gift, "note_len": len(note), "dry_run": True})
                continue
            p = subprocess.run(
                ["curl", "-sS", "-X", "POST", f"{BASE}/v2/gifts",
                 "-H", f"@{hdr}",
                 "-H", "content-type: application/json",
                 "-H", f"idempotency-key: new-year-2026-{pid}",
                 "--data-binary", "@-", "-w", "\n%{http_code}"],
                input=json.dumps(body), capture_output=True, text=True)
            out = p.stdout.rsplit("\n", 1)
            resp, code = (out[0], out[1]) if len(out) == 2 else (p.stdout, "?")
            results.append({"who": pid, "gift": gift, "http": code,
                            "response": resp.strip(), "curl_err": p.stderr.strip() or None})
    finally:
        os.remove(hdr)
    print(json.dumps(results, indent=1))

if __name__ == "__main__":
    main()
