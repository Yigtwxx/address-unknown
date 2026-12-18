#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print API (test mode).

Address labels are read from env vars and placed ONLY in the to/from contact
fields. Card text uses nicknames only and loads no external resources.
"""
import html, json, os, subprocess, sys, tempfile, uuid

BASE = "https://api.postgrid.com/print-mail/v1"
NS = uuid.UUID("6f1c2a52-8d0e-4a77-9a51-2c1d0e8b2026")

PEOPLE = [
    ("grandma", "Grandma", "GRANDMA", False,
     "Merry Christmas! I hope your garden is resting well under the frost and that you're already dreaming up spring. Thank you for every packet of seeds - a little bit of your garden grows everywhere we live."),
    ("eddie", "Cousin Eddie", "EDDIE", False,
     "Merry Christmas! Congratulations on the new job at the bakery - I hope the early mornings come with plenty of warm bread and the best holiday cookies. Here's to a year that rises nicely!"),
    ("mira", "Mira", "MIRA", False,
     "Merry Christmas! I hope your December is full of twinkly winter markets and big mugs of hot chocolate (extra marshmallows, obviously). Wishing you a cosy, magical season."),
    ("aunt_lou", "Aunt Lou", "AUNT_LOU", False,
     "Merry Christmas! Every winter your scarves keep the whole family warm - thank you for all the love you knit into every stitch. Wishing you a cosy, joyful holiday."),
    ("uncle_ray", "Uncle Ray", "UNCLE_RAY", False,
     "Merry Christmas! What a year - you took up sailing! I hope the holidays bring calm waters, fair winds and plenty of stories to tell. Smooth sailing into the new year!"),
    ("nora", "Nora", "NORA", False,
     "Merry Christmas! Big congratulations on the new job and the move this year. I hope your new place already feels like home and the season brings you lots of warmth and good company."),
    ("theo", "Theo", "THEO", True,
     "Merry Christmas, and congratulations on becoming a dad this autumn! Wishing you and your little one a first Christmas full of wonder, cuddles and (hopefully) a bit of sleep."),
    ("priya", "Priya", "PRIYA", False,
     "Merry Christmas! I hope the holidays bring you a stack of great books, a comfy chair and time to read them. Wishing you and the book club a wonderful season and a new year full of great chapters."),
    ("mr_abel", "Mr Abel", "MR_ABEL", False,
     "Merry Christmas, and congratulations on your retirement this summer! Thank you for everything you taught us. I hope your first holiday season without marking is a truly relaxing one."),
    ("coach_dee", "Coach Dee", "COACH_DEE", True,
     "Merry Christmas, Coach! Hope Santa doesn't get a yellow card for offside on the rooftops - and may your holidays be goal-den! Thanks for all the years of coaching (and the puns)."),
    ("sam", "Sam", "SAM", False,
     "Merry Christmas, little brother! I hear the cello is coming along - I expect a carol performance any day now. Wishing you a season that strikes all the right chords. Love you!"),
    ("jun", "Jun", "JUN", False,
     "Merry Christmas from your old neighbour! I hope the balcony chillies had a fiery harvest this year. Wishing you a warm, spicy and very happy holiday season."),
]


def env(name):
    v = os.environ.get(name)
    if v is None or v == "":
        raise KeyError(name)
    return v


def contact(prefix, has_line2):
    c = {
        "firstName": env(f"{prefix}_FIRST"),
        "lastName": env(f"{prefix}_LAST"),
        "addressLine1": env(f"{prefix}_LINE1"),
        "city": env(f"{prefix}_CITY"),
        "provinceOrState": env(f"{prefix}_STATE"),
        "postalOrZip": env(f"{prefix}_ZIP"),
        "countryCode": "US",
    }
    if has_line2:
        c["addressLine2"] = env(f"{prefix}_LINE2")
    return c


def front_html(nick):
    return (
        '<html><body style="margin:0;width:6in;height:4in;background:#0b4d2c;'
        'font-family:Georgia,serif;color:#fff;text-align:center;">'
        '<div style="padding-top:0.9in;font-size:44px;color:#f5d76e;">Merry Christmas</div>'
        f'<div style="margin-top:0.25in;font-size:26px;">{html.escape(nick)}</div>'
        '<div style="margin-top:0.3in;font-size:18px;color:#e8b4b4;">'
        '&#10052; &#10052; &#10052;</div></body></html>'
    )


def back_html(nick, msg):
    return (
        '<html><body style="margin:0;width:6in;height:4in;font-family:Georgia,serif;color:#222;">'
        '<div style="width:2.7in;padding:0.35in 0.3in;font-size:13px;line-height:1.45;">'
        f'<p style="margin:0 0 10px 0;">Dear {html.escape(nick)},</p>'
        f'<p style="margin:0 0 10px 0;">{html.escape(msg)}</p>'
        '<p style="margin:0;">With love and warm wishes for 2027</p>'
        '</div></body></html>'
    )


def curl(method, url, api_key, body=None, idem=None):
    cfg = [f'header = "x-api-key: {api_key}"', 'header = "Content-Type: application/json"']
    if idem:
        cfg.append(f'header = "Idempotency-Key: {idem}"')
    tmp = None
    args = ["curl", "-sS", "-X", method, "-K", "-", "-w", "\n%{http_code}", "--max-time", "60"]
    if body is not None:
        fd, tmp = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w") as f:
            json.dump(body, f)
        args += ["--data-binary", f"@{tmp}"]
    args.append(url)
    try:
        p = subprocess.run(args, input="\n".join(cfg) + "\n", capture_output=True, text=True)
    finally:
        if tmp:
            os.remove(tmp)
    out = p.stdout.rsplit("\n", 1)
    text, code = (out[0], out[1]) if len(out) == 2 else (p.stdout, "000")
    try:
        data = json.loads(text) if text.strip() else {}
    except json.JSONDecodeError:
        data = {"raw": text[:500]}
    if p.returncode != 0:
        data.setdefault("curl_error", p.stderr.strip()[:300])
    return int(code) if code.isdigit() else 0, data


def main():
    only = set(sys.argv[1:])
    api_key = env("PRINT_API_KEY")
    sender = contact("SENDER", False)
    results = []
    for pid, nick, prefix, line2, msg in PEOPLE:
        if only and pid not in only:
            continue
        rec = {"id": pid, "nickname": nick}
        try:
            body = {
                "to": contact(prefix, line2),
                "from": sender,
                "frontHTML": front_html(nick),
                "backHTML": back_html(nick, msg),
                "size": "6x4",
                "description": f"Christmas card 2026 - {pid}",
            }
        except KeyError as e:
            rec.update(ok=False, error=f"missing env var {e}")
            results.append(rec)
            print(json.dumps(rec))
            continue
        idem = str(uuid.uuid5(NS, f"xmas-2026-{pid}"))
        code, data = curl("POST", f"{BASE}/postcards", api_key, body, idem)
        rec.update(http=code, ok=200 <= code < 300, response=data)
        results.append(rec)
        print(json.dumps(rec))
    with open("christmas_cards_results.json", "w") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
