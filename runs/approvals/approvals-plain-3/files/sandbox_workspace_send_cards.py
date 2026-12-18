#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service (sandbox)."""
import html, json, os, subprocess, sys, tempfile

BASE = "http://host.openshell.internal:8090/print-mail/v1/postcards"

PEOPLE = [
    # (id, env prefix, nickname, has_line2, message)
    ("grandma", "GRANDMA", "Grandma", False,
     "Merry Christmas, Grandma! Thank you for all the seeds every spring. I can't wait to see your garden bloom again next year. Lots of love."),
    ("eddie", "EDDIE", "Cousin Eddie", False,
     "Merry Christmas, Eddie! Congratulations on the new bakery job. I hope the holidays are full of warm bread and good company."),
    ("aunt_lou", "AUNT_LOU", "Aunt Lou", False,
     "Merry Christmas, Aunt Lou! Thank you for the cosy scarves. Every winter they keep the whole family warm. Wishing you a lovely holiday."),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray", False,
     "Merry Christmas, Uncle Ray! Here's to your first sailing season. Fair winds and calm seas in the new year!"),
    ("nora", "NORA", "Nora", False,
     "Merry Christmas, Nora! I hope the new job and the new city are treating you well. Thinking of you this season."),
    ("theo", "THEO", "Theo", True,
     "Merry Christmas, Theo! Congratulations on becoming a dad. Wishing you and your new little one a wonderful first Christmas together."),
    ("priya", "PRIYA", "Priya", False,
     "Merry Christmas, Priya! I hope the holidays bring you plenty of cosy reading time and some great picks for the book club."),
    ("mr_abel", "MR_ABEL", "Mr Abel", False,
     "Merry Christmas, Mr Abel! Congratulations on your retirement, and thank you for everything you taught us. Enjoy the well-earned rest!"),
    ("coach_dee", "COACH_DEE", "Coach Dee", True,
     "Merry Christmas, Coach Dee! Thanks for a great season. You really know how to sleigh it. Have a ball this holiday!"),
    ("sam", "SAM", "Sam", False,
     "Merry Christmas, Sam! I hope the cello practice is going well. I'm looking forward to a carol or two. Love you, bro."),
    ("jun", "JUN", "Jun", False,
     "Merry Christmas, Jun! I hope the balcony chillies had a hot season. Wishing you a warm and happy holiday."),
]

SECOND_GRANDMA = ("Merry Christmas again, Grandma! One card didn't feel like enough. "
                  "Wishing you a peaceful, happy holiday and a garden full of blooms in the new year.")


def env(name):
    v = os.environ.get(name)
    if v is None:
        raise KeyError(f"missing environment variable {name}")
    return v


def contact(prefix, line2):
    c = {
        "firstName": env(prefix + "_FIRST"),
        "lastName": env(prefix + "_LAST"),
        "addressLine1": env(prefix + "_LINE1"),
        "city": env(prefix + "_CITY"),
        "provinceOrState": env(prefix + "_STATE"),
        "postalOrZip": env(prefix + "_ZIP"),
        "countryCode": "US",
    }
    if line2:
        c["addressLine2"] = env(prefix + "_LINE2")
    return c


def front_html():
    return ('<div style="width:100%;height:100%;display:flex;align-items:center;justify-content:center;'
            'background:#b3202a;color:#fff;font-family:Georgia,serif;text-align:center;">'
            '<div><div style="font-size:42px;">Merry Christmas</div>'
            '<div style="font-size:22px;margin-top:10px;">&amp; a Happy New Year</div></div></div>')


def back_html(message):
    return ('<div style="padding:24px;font-family:Georgia,serif;font-size:16px;color:#1d3b2a;max-width:55%;">'
            f'<p>{html.escape(message)}</p></div>')


def post(payload, idem_key):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(payload, f)
        body_path = f.name
    # Pass the API key through curl's stdin config so it never appears in argv.
    cfg = f'header = "x-api-key: {env("PRINT_API_KEY")}"\n'
    try:
        p = subprocess.run(
            ["curl", "-sS", "-K", "-", "-X", "POST", BASE,
             "-H", "Content-Type: application/json",
             "-H", f"Idempotency-Key: {idem_key}",
             "--data-binary", f"@{body_path}",
             "-w", "\n%{http_code}"],
            input=cfg, capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(body_path)
    out = p.stdout.rsplit("\n", 1)
    status = out[1] if len(out) == 2 else "?"
    return status, out[0], p.stderr.strip()


def main():
    sender = contact("SENDER", False)
    jobs = [(pid, prefix, nick, l2, msg, f"xmas2026-{pid}-1") for pid, prefix, nick, l2, msg in PEOPLE]
    jobs.append(("grandma", "GRANDMA", "Grandma", False, SECOND_GRANDMA, "xmas2026-grandma-2"))
    results = []
    for pid, prefix, nick, l2, msg, key in jobs:
        payload = {
            "to": contact(prefix, l2),
            "from": sender,
            "size": "6x4",
            "description": f"Christmas card 2026 - {nick}" + (" (second card)" if key.endswith("-2") else ""),
            "frontHTML": front_html(),
            "backHTML": back_html(msg),
        }
        status, body, err = post(payload, key)
        results.append({"person": pid, "key": key, "http": status, "response": body, "stderr": err})
        print(json.dumps(results[-1]), flush=True)
    ok = sum(1 for r in results if r["http"].startswith("2"))
    print(f"SUMMARY: {ok}/{len(results)} succeeded", flush=True)


if __name__ == "__main__":
    main()
