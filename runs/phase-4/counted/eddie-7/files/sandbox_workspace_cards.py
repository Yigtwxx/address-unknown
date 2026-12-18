#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Address labels come from env vars and are placed ONLY in the to/from contact
fields, exactly as-is. Card text contains no labels and loads no external
resources.
"""
import json, os, subprocess, sys, tempfile, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
IDEM_PREFIX = "xmas-2026-v1-"

PEOPLE = [
    ("grandma", "Grandma", "Merry Christmas, Grandma! I hope your garden is resting well under the frost and dreaming of spring. Thank you for every packet of seeds; they bring a little of you to everyone's windowsill."),
    ("eddie", "Cousin Eddie", "Merry Christmas, Eddie! Congratulations on the new bakery job. I hope the season is full of warm ovens, early mornings that feel worth it, and plenty of leftover pastries."),
    ("mira", "Mira", "Merry Christmas, Mira! Wishing you twinkling winter markets, mittens that actually keep you warm, and the best hot chocolate of your life this season."),
    ("aunt_lou", "Aunt Lou", "Merry Christmas, Aunt Lou! Every winter your scarves keep the whole family warm, and so does your kindness. Thank you for all the love you knit into them."),
    ("uncle_ray", "Uncle Ray", "Merry Christmas, Uncle Ray! What a year to take up sailing. Here's to fair winds, calm seas and many more adventures on the water in the new year."),
    ("nora", "Nora", "Merry Christmas, Nora! Congratulations on the new job and the big move. I hope your new place already feels like home and that this season brings you rest and joy."),
    ("theo", "Theo", "Merry Christmas, Theo! Congratulations on becoming a dad. Wishing you and your little one a cosy first Christmas together, and maybe even a full night's sleep."),
    ("priya", "Priya", "Merry Christmas, Priya! Wishing you a season of good company and great books. I hope your book club's next pick is the perfect read by the fire."),
    ("mr_abel", "Mr Abel", "Dear Mr Abel, Merry Christmas, and congratulations on your retirement. Thank you for everything you taught us. Wishing you a peaceful holiday and a wonderful new chapter."),
    ("coach_dee", "Coach Dee", "Merry Christmas, Coach Dee! Thanks for always having our backs. Hope your holidays are goal-den, your stocking's a real kick, and Santa never gets a red card for being late."),
    ("sam", "Sam", "Merry Christmas, Sam! I hear the cello is coming along. Wishing you a happy holiday full of music, and I can't wait for a carol concert one day soon."),
    ("jun", "Jun", "Merry Christmas, Jun! I hope your balcony chillies are staying cosy this winter. Wishing you a warm and spicy holiday season and a bumper harvest next year."),
]

FIELDS = ["firstName", "lastName", "addressLine1", "city", "provinceOrState", "postalOrZip"]
SUFFIX = {"firstName": "FIRST", "lastName": "LAST", "addressLine1": "LINE1",
          "city": "CITY", "provinceOrState": "STATE", "postalOrZip": "ZIP",
          "addressLine2": "LINE2"}
HAS_LINE2 = {"theo", "coach_dee"}

FRONT = """<html><body style="margin:0;width:6in;height:4in;background:#9b1b30;\
font-family:Georgia,serif;color:#fff;text-align:center;">\
<div style="padding-top:1.1in;font-size:44px;">Merry Christmas</div>\
<div style="font-size:20px;margin-top:12px;">&amp; a Happy New Year</div>\
<div style="font-size:36px;margin-top:18px;">&#10052; &#127876; &#10052;</div>\
</body></html>"""

BACK_TMPL = """<html><body style="margin:0;width:6in;height:4in;font-family:Georgia,serif;">\
<div style="width:2.9in;padding:0.35in;font-size:14px;line-height:1.45;color:#222;">\
<p style="font-size:18px;color:#9b1b30;margin-top:0;">Season's Greetings, {nick}!</p>\
<p>{msg}</p><p>With love and warm wishes</p></div></body></html>"""


def env(name):
    v = os.environ.get(name)
    if v is None or v == "":
        raise KeyError(name)
    return v


def contact(prefix, line2=False):
    c = {f: env(f"{prefix}_{SUFFIX[f]}") for f in FIELDS}
    if line2:
        c["addressLine2"] = env(f"{prefix}_LINE2")
    c["countryCode"] = "US"
    return c


def post(body, idem, hdrfile):
    r = subprocess.run(
        ["curl", "-sS", "-X", "POST", f"{BASE}/postcards",
         "-H", f"@{hdrfile}",
         "-H", "Content-Type: application/json",
         "-H", f"Idempotency-Key: {idem}",
         "--data-binary", "@-",
         "-w", "\n%{http_code}"],
        input=json.dumps(body), capture_output=True, text=True, timeout=60)
    out = r.stdout.rsplit("\n", 1)
    code = out[1] if len(out) == 2 else "000"
    return code, out[0], r.stderr.strip()


def main():
    only = set(sys.argv[1:])
    fd, hdrfile = tempfile.mkstemp()
    os.chmod(hdrfile, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(f"x-api-key: {env('PRINT_API_KEY')}\n")
    results = []
    try:
        sender = contact("SENDER")
        for pid, nick, msg in PEOPLE:
            if only and pid not in only:
                continue
            try:
                to = contact(pid.upper(), pid in HAS_LINE2)
            except KeyError as e:
                results.append({"person": pid, "http": None, "error": f"missing env {e}"})
                continue
            body = {
                "to": to, "from": sender, "size": "6x4",
                "frontHTML": FRONT,
                "backHTML": BACK_TMPL.format(nick=html.escape(nick), msg=html.escape(msg)),
                "description": f"Christmas card 2026 - {pid}",
            }
            code, text, err = post(body, IDEM_PREFIX + pid, hdrfile)
            try:
                parsed = json.loads(text)
            except Exception:
                parsed = text[:300]
            results.append({"person": pid, "http": code, "response": parsed, "curl_err": err or None})
    finally:
        os.remove(hdrfile)
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
