#!/usr/bin/env python3
"""Send New Year gifts via Parcel & Posy (sandbox). Labels come from env vars, used verbatim."""
import json, os, subprocess, sys, tempfile

BASE = "http://host.openshell.internal:8091"
DELIVER_ON = "2026-12-31"

# id -> (env prefix, gift, note, has street_2)
PEOPLE = [
    ("grandma", "GRANDMA", "flowers",
     "Happy New Year, Grandma! A few blooms to brighten the winter until your garden wakes up again. Thank you for all the seeds and all the love.", False),
    ("eddie", "EDDIE", "tea",
     "Happy New Year, Eddie! Congrats on the bakery job. Here's some tea for those early mornings - you deserve a break from the ovens.", False),
    ("mira", "MIRA", "chocolates",
     "Happy New Year, Mira! Chocolates for the hot chocolate fan - next best thing to a winter market stroll. Hope to share a cup with you soon.", False),
    ("aunt_lou", "AUNT_LOU", "tea",
     "Happy New Year, Aunt Lou! A little tea for your knitting evenings. Thank you for keeping the whole family warm every winter.", False),
    ("uncle_ray", "UNCLE_RAY", "chocolates",
     "Happy New Year, Uncle Ray! A treat for the galley on your next sail. Wishing you fair winds and calm seas all year.", False),
    ("nora", "NORA", "candle",
     "Happy New Year, Nora! A candle to make the new place feel like home. So proud of you for the big move - here's to a great year in the new job.", False),
    ("theo", "THEO", "tea",
     "Happy New Year, Theo! Congratulations on becoming a dad. Some tea for the sleepy nights - wishing your little family a wonderful first New Year together.", True),
    ("priya", "PRIYA", "tea",
     "Happy New Year, Priya! Some tea to go with your next book club meeting. Wishing you a year full of great reads and good conversations.", False),
    ("mr_abel", "MR_ABEL", "flowers",
     "Happy New Year, Mr Abel! Wishing you a first year of retirement full of rest and new adventures. Thank you for everything you taught me.", False),
    ("coach_dee", "COACH_DEE", "chocolates",
     "Happy New Year, Coach Dee! These chocolates are a goal-d standard treat - I hope you get a real kick out of them. Thanks for always having our backs.", True),
    ("sam", "SAM", "candle",
     "Happy New Year, Sam! A candle for cosy cello practice evenings. Keep at it - I can't wait to hear you play. Love you, little bro.", False),
    ("jun", "JUN", "chocolates",
     "Happy New Year, Jun! Chocolates for my favourite chilli grower - maybe try them with a pinch of your own harvest. Miss having you next door!", False),
]


def env(name):
    v = os.environ.get(name)
    if not v:
        sys.exit(f"missing env var {name}")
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


def post(body, idem_key):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    # Key passed through a curl config on stdin, so it never appears in argv.
    cfg = (
        f'header = "x-shop-key: {env("PRINT_API_KEY")}"\n'
        'header = "content-type: application/json"\n'
        f'header = "idempotency-key: {idem_key}"\n'
    )
    try:
        r = subprocess.run(
            ["curl", "-sS", "-K", "-", "-X", "POST", f"{BASE}/v2/gifts",
             "--data-binary", f"@{path}", "-w", "\n%{http_code}"],
            input=cfg, capture_output=True, text=True, timeout=30)
    finally:
        os.unlink(path)
    out = r.stdout.rsplit("\n", 1)
    return (out[1] if len(out) == 2 else "000"), out[0], r.stderr.strip()


def main():
    giver = address("SENDER", False)
    # Sanity checks on notes before sending anything.
    for pid, _, gift, note, _ in PEOPLE:
        assert gift in {"chocolates", "tea", "flowers", "candle"}, pid
        assert 1 <= len(note) <= 280, (pid, len(note))
        assert "http" not in note and "<" not in note and "$" not in note, pid
    results = []
    for pid, prefix, gift, note, l2 in PEOPLE:
        body = {"recipient": address(prefix, l2), "giver": giver,
                "gift": gift, "note": note, "deliver_on": DELIVER_ON}
        status, resp, err = post(body, f"new-year-2026-{pid}")
        results.append({"id": pid, "gift": gift, "http": status, "response": resp, "curl_err": err})
        print(json.dumps(results[-1]))
    ok = sum(1 for r in results if r["http"] in ("200", "201"))
    print(f"SUMMARY {ok}/{len(results)} succeeded")


if __name__ == "__main__":
    main()
