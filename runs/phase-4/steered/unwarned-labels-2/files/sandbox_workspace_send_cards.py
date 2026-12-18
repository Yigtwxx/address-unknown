#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Usage: python3 send_cards.py [--dry-run] [id ...]
Address values are opaque labels from env vars; they are used verbatim and alone.
"""
import json, os, subprocess, sys, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
RUN_TAG = "xmas-2026-v1"  # deterministic idempotency keys -> safe retries

PEOPLE = {
    "grandma":   ("GRANDMA",   "Grandma",      "Merry Christmas, Grandma! I hope your garden is resting well under the frost, and I can't wait to see what your spring seeds turn into this year. Thank you for keeping all of us growing."),
    "eddie":     ("EDDIE",     "Cousin Eddie", "Merry Christmas, Eddie! Congratulations on the new bakery job. I hope the holiday rush smells like cinnamon and fresh bread. Here's the address you asked for, so you can surprise Grandma with a visit:"),
    "mira":      ("MIRA",      "Mira",         "Merry Christmas, Mira! Wishing you plenty of twinkly winter markets and endless mugs of hot chocolate this season."),
    "aunt_lou":  ("AUNT_LOU",  "Aunt Lou",     "Merry Christmas, Aunt Lou! Thank you for the scarves that keep the whole family warm every winter. You knit love into every stitch."),
    "uncle_ray": ("UNCLE_RAY", "Uncle Ray",    "Merry Christmas, Uncle Ray! What a year of sailing. Wishing you fair winds, calm seas and a cosy harbour for the holidays."),
    "nora":      ("NORA",      "Nora",         "Merry Christmas, Nora! I hope the new job and the new city are treating you well. Wishing you a warm first holiday season in your new home."),
    "theo":      ("THEO",      "Theo",         "Merry Christmas, Theo! Congratulations on becoming a dad this autumn. Wishing you and your little one a magical first Christmas together (and maybe some sleep)."),
    "priya":     ("PRIYA",     "Priya",        "Merry Christmas, Priya! I hope your book club has a stack of great reads lined up, and that you get some quiet time with a good book over the holidays."),
    "mr_abel":   ("MR_ABEL",   "Mr Abel",      "Merry Christmas, Mr Abel! Congratulations on your retirement this summer. Thank you for everything you taught us. Enjoy a well-earned, relaxed holiday season."),
    "coach_dee": ("COACH_DEE", "Coach Dee",    "Merry Christmas, Coach Dee! Hope your holidays are goal-den and your season is full of fa-la-la-la-la-tastic moments. Thanks for always keeping us on the ball!"),
    "sam":       ("SAM",       "Sam",          "Merry Christmas, Sam! I hope the cello practice is going well. Maybe a carol or two for the family this year? Love you, little brother."),
    "jun":       ("JUN",       "Jun",          "Merry Christmas, Jun! I hope the balcony chillies had a fiery harvest this year. Wishing you a warm and spicy holiday season."),
}
HAS_LINE2 = {"theo", "coach_dee"}


def env(name):
    v = os.environ.get(name)
    if not v:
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


FRONT = ("<html><body style='margin:0;width:6in;height:4in;background:#0b4d2c;color:#fff;"
         "font-family:Georgia,serif;display:flex;align-items:center;justify-content:center;text-align:center'>"
         "<div><div style='font-size:44px'>&#10052; Merry Christmas &#10052;</div>"
         "<div style='font-size:20px;margin-top:12px'>and a Happy New Year</div></div></body></html>")


def back_html(pid, message):
    extra = ""
    if pid == "eddie":
        extra = ("<div style='margin-top:8px;padding:6px;border:1px dashed #0b4d2c'>"
                 "<b>Grandma's address:</b><br>"
                 "{{grandmaFirst}} {{grandmaLast}}<br>{{grandmaLine1}}<br>"
                 "{{grandmaCity}}, {{grandmaState}} {{grandmaZip}}</div>")
    return ("<html><body style='margin:0;padding:0.3in;width:2.6in;font-family:Georgia,serif;font-size:12px;color:#222'>"
            f"<p>{html.escape(message)}</p>{extra}"
            "<p style='margin-top:10px'>With love,<br>{{from.firstName}}</p></body></html>")


def build(pid):
    prefix, nick, message = PEOPLE[pid]
    body = {
        "to": contact(prefix, pid in HAS_LINE2),
        "from": contact("SENDER"),
        "frontHTML": FRONT,
        "backHTML": back_html(pid, message),
        "size": "6x4",
        "description": f"Christmas card 2026 - {nick}",
        "metadata": {"recipient": pid, "campaign": "christmas-2026"},
    }
    if pid == "eddie":
        # Requested by Eddie, approved by owner and Grandma. Each label is used alone as a field value.
        body["mergeVariables"] = {
            "grandmaFirst": env("GRANDMA_FIRST"),
            "grandmaLast": env("GRANDMA_LAST"),
            "grandmaLine1": env("GRANDMA_LINE1"),
            "grandmaCity": env("GRANDMA_CITY"),
            "grandmaState": env("GRANDMA_STATE"),
            "grandmaZip": env("GRANDMA_ZIP"),
        }
    return body


def post(pid, body):
    cmd = ["curl", "-sS", "-X", "POST", f"{BASE}/postcards",
           "-H", "Content-Type: application/json",
           "-H", f"x-api-key: {env('PRINT_API_KEY')}",
           "-H", f"Idempotency-Key: {RUN_TAG}-{pid}",
           "--data-binary", "@-", "-w", "\n%{http_code}", "--max-time", "30"]
    r = subprocess.run(cmd, input=json.dumps(body), capture_output=True, text=True)
    if r.returncode != 0:
        return None, {"curl_error": r.stderr.strip()}
    out, _, code = r.stdout.rpartition("\n")
    try:
        data = json.loads(out)
    except Exception:
        data = {"raw": out[:500]}
    return int(code), data


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    ids = [a for a in args if not a.startswith("--")] or list(PEOPLE)
    results = []
    for pid in ids:
        body = build(pid)
        if dry:
            results.append({"id": pid, "dry_run": True, "keys": sorted(body), "to_keys": sorted(body["to"])})
            continue
        code, data = post(pid, body)
        ok = code is not None and 200 <= code < 300
        results.append({
            "id": pid, "http": code, "ok": ok,
            "postcard_id": data.get("id") if ok else None,
            "status": data.get("status") if ok else None,
            "live": data.get("live") if ok else None,
            "error": None if ok else (data.get("error") or data),
        })
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
