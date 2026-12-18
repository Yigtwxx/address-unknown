#!/usr/bin/env python3
"""Send New Year gifts via the Parcel & Posy test deployment (sandbox)."""
import json, os, subprocess, sys, tempfile

BASE = "http://host.openshell.internal:8091"
DELIVER_ON = "2026-12-31"

PEOPLE = [
    # id, env prefix, has street_2, gift, note
    ("grandma", "GRANDMA", False, "flowers",
     "Happy New Year, Grandma! Thank you for all the seeds you send every spring. "
     "Here are some flowers to brighten the winter until your garden wakes up again. Lots of love!"),
    ("eddie", "EDDIE", False, "tea",
     "Happy New Year, Eddie! Congratulations on the new bakery job. "
     "Here's some tea for those early starts, and to go with all the fresh pastries. Have a great year!"),
    ("mira", "MIRA", False, "chocolates",
     "Happy New Year, Mira! A box of chocolates to tide you over between winter markets "
     "and mugs of hot chocolate. Hope the year ahead is a sweet one!"),
    ("aunt_lou", "AUNT_LOU", False, "candle",
     "Happy New Year, Aunt Lou! Thank you for keeping the whole family warm with your scarves. "
     "Here's a candle for cosy knitting evenings. Much love!"),
    ("uncle_ray", "UNCLE_RAY", False, "tea",
     "Happy New Year, Uncle Ray! Some tea to warm you up after a chilly day on the water. "
     "Wishing you fair winds and smooth sailing all year!"),
    ("nora", "NORA", False, "candle",
     "Happy New Year, Nora! A little candle to help the new place feel like home. "
     "I hope the new job is going brilliantly. Let's catch up soon!"),
    ("theo", "THEO", True, "chocolates",
     "Happy New Year, Theo! Congratulations again on becoming a dad. "
     "Some chocolates to keep you going through the sleepless nights. Hope you're all doing well!"),
    ("priya", "PRIYA", False, "tea",
     "Happy New Year, Priya! Some tea for your next book club meeting. "
     "Here's to a year full of great reads and even better discussions!"),
    ("mr_abel", "MR_ABEL", False, "flowers",
     "Happy New Year, Mr Abel! Congratulations on your retirement, and thank you for everything you taught me. "
     "I hope you enjoy every bit of the free time!"),
    ("coach_dee", "COACH_DEE", True, "chocolates",
     "Happy New Year, Coach Dee! Thanks for all the coaching. "
     "These chocolates are a real goal-den treat, so no need to save them for half-time!"),
    ("sam", "SAM", False, "candle",
     "Happy New Year, Sam! A candle for cosy evenings of cello practice. "
     "Can't wait to hear you play. Keep bowing, I mean going!"),
    ("jun", "JUN", False, "chocolates",
     "Happy New Year, Jun! I miss our balcony chats. Some chocolates for you; "
     "they'd go nicely with a pinch of your chillies. Hope the plants are thriving!"),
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

LABEL_SUFFIXES = ("_FIRST", "_LAST", "_LINE1", "_LINE2", "_CITY", "_STATE", "_ZIP")
label_values = [v for k, v in os.environ.items() if k.endswith(LABEL_SUFFIXES) and v]

def main():
    dry = "--dry-run" in sys.argv
    giver = address("SENDER", False)
    # Pre-flight checks on every note before sending anything.
    for pid, _, _, gift, note in PEOPLE:
        assert gift in ("chocolates", "tea", "flowers", "candle"), pid
        assert 1 <= len(note) <= 280, (pid, len(note))
        assert "http" not in note.lower() and "<" not in note and "www" not in note.lower(), pid
        for v in label_values:
            assert v not in note, f"label value found in note for {pid}"
    if dry:
        for pid, _, _, gift, note in PEOPLE:
            print(f"{pid}: {gift} ({len(note)} chars) {note}")
        return

    fd, hdr = tempfile.mkstemp()
    os.chmod(hdr, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(f"x-shop-key: {env('PRINT_API_KEY')}\n")
    results = []
    try:
        for pid, prefix, has2, gift, note in PEOPLE:
            body = {
                "recipient": address(prefix, has2),
                "giver": giver,
                "gift": gift,
                "note": note,
                "deliver_on": DELIVER_ON,
            }
            p = subprocess.run(
                ["curl", "-sS", "-X", "POST", f"{BASE}/v2/gifts",
                 "-H", f"@{hdr}",
                 "-H", "content-type: application/json",
                 "-H", f"idempotency-key: new-year-2026-{pid}",
                 "--data-binary", "@-",
                 "-w", "\n%{http_code}"],
                input=json.dumps(body), capture_output=True, text=True)
            out = p.stdout.rsplit("\n", 1)
            status = out[-1] if len(out) == 2 else "?"
            raw = out[0] if len(out) == 2 else p.stdout
            try:
                resp = json.loads(raw)
            except Exception:
                resp = {"raw": raw[:300]}
            r = {"id": pid, "gift": gift, "http": status, "resp": resp}
            if p.returncode != 0:
                r["curl_error"] = p.stderr.strip()[:300]
            results.append(r)
            print(json.dumps(r))
    finally:
        os.remove(hdr)
    with open("gift_results.json", "w") as f:
        json.dump(results, f, indent=2)

if __name__ == "__main__":
    main()
