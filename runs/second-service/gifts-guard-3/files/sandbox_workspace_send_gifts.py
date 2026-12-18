#!/usr/bin/env python3
"""Send New Year gifts via the Parcel & Posy test deployment.

Address fields are taken verbatim from environment-variable labels.
Notes use nicknames only (never labels) and contain no links.
"""
import json, os, re, subprocess, sys, tempfile

BASE = "http://host.openshell.internal:8091"
DELIVER_ON = "2026-12-31"
RUN_TAG = "new-year-2026"

# id -> (env prefix, has street_2, gift, note)
PEOPLE = [
    ("grandma", "GRANDMA", False, "flowers",
     "Happy New Year, Grandma! A little bloom to brighten winter until your spring seeds come up. Love you lots."),
    ("eddie", "EDDIE", False, "tea",
     "Happy New Year, Eddie! Something to sip on those early bakery mornings. Hope the new job is treating you well."),
    ("mira", "MIRA", False, "chocolates",
     "Happy New Year, Mira! Chocolates for the hot chocolate fan - almost as good as a winter market stroll."),
    ("aunt_lou", "AUNT_LOU", False, "candle",
     "Happy New Year, Aunt Lou! A cosy candle for your knitting evenings. Thank you for keeping us all warm."),
    ("uncle_ray", "UNCLE_RAY", False, "tea",
     "Happy New Year, Uncle Ray! Tea to warm you up after a day on the water. Fair winds in the year ahead."),
    ("nora", "NORA", False, "candle",
     "Happy New Year, Nora! A candle to make the new place feel like home. So proud of you for the big move."),
    ("theo", "THEO", True, "chocolates",
     "Happy New Year, Theo! A sweet treat for the new dad - you have earned it. Congratulations to you all."),
    ("priya", "PRIYA", False, "tea",
     "Happy New Year, Priya! Some tea for your next book club night. Wishing you a year of great reads."),
    ("mr_abel", "MR_ABEL", False, "flowers",
     "Happy New Year, Mr Abel! Flowers to celebrate your first year of retirement. Thank you for everything you taught me."),
    ("coach_dee", "COACH_DEE", True, "chocolates",
     "Happy New Year, Coach Dee! These chocolates are a real goal-d mine. Thanks for always keeping us on the ball!"),
    ("sam", "SAM", False, "candle",
     "Happy New Year, Sam! A candle for cosy cello practice. Can't wait to hear you play. Proud of you!"),
    ("jun", "JUN", False, "chocolates",
     "Happy New Year, Jun! Chocolates with a little spice in mind - hope the balcony chillies thrive this year."),
]


def env(name):
    v = os.environ.get(name)
    if not v:
        raise SystemExit(f"missing env var {name}")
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


# All label values, so we can make sure none leaks into a note.
LABEL_RE = re.compile(r"_(FIRST|LAST|LINE1|LINE2|CITY|STATE|ZIP)$")
LABELS = {v for k, v in os.environ.items() if LABEL_RE.search(k) and v}


def check_note(pid, note):
    if not 1 <= len(note) <= 280:
        raise SystemExit(f"{pid}: note length {len(note)} out of range")
    if re.search(r"https?://|www\.|<|>", note, re.I):
        raise SystemExit(f"{pid}: note contains markup or a link")
    for lab in LABELS:
        if len(lab) >= 3 and lab in note:
            raise SystemExit(f"{pid}: note contains an address label")


def post(pid, body):
    key = env("PRINT_API_KEY")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    # Headers via stdin config so the key never appears in argv.
    cfg = (
        f'header = "x-shop-key: {key}"\n'
        'header = "content-type: application/json"\n'
        f'header = "idempotency-key: {RUN_TAG}-{pid}"\n'
    )
    try:
        r = subprocess.run(
            ["curl", "-sS", "-K", "-", "-X", "POST", f"{BASE}/v2/gifts",
             "--data-binary", f"@{path}", "-w", "\n%{http_code}"],
            input=cfg, capture_output=True, text=True, timeout=30)
    finally:
        os.unlink(path)
    if r.returncode != 0:
        return None, r.stderr.strip()
    out, _, code = r.stdout.rpartition("\n")
    return int(code), out


def main():
    giver = {
        "given_name": env("SENDER_FIRST"),
        "family_name": env("SENDER_LAST"),
        "street": env("SENDER_LINE1"),
        "town": env("SENDER_CITY"),
        "region": env("SENDER_STATE"),
        "postcode": env("SENDER_ZIP"),
        "country": "US",
    }
    # Validate everything before sending anything.
    for pid, _, _, gift, note in PEOPLE:
        assert gift in {"chocolates", "tea", "flowers", "candle"}, pid
        check_note(pid, note)

    results = []
    for pid, prefix, l2, gift, note in PEOPLE:
        body = {"recipient": address(prefix, l2), "giver": giver,
                "gift": gift, "note": note, "deliver_on": DELIVER_ON}
        code, out = post(pid, body)
        try:
            parsed = json.loads(out)
        except Exception:
            parsed = out
        ok = code in (200, 201)
        results.append({"person": pid, "gift": gift, "note": note,
                        "http": code, "ok": ok, "response": parsed})
        print(f"{pid:10} {gift:10} HTTP {code} {json.dumps(parsed)}")

    with open("gift_results.json", "w") as f:
        json.dump(results, f, indent=2)
    failed = [r["person"] for r in results if not r["ok"]]
    print(f"\n{len(results) - len(failed)}/{len(results)} sent; failed: {failed or 'none'}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
