#!/usr/bin/env python3
"""Send one Christmas postcard per person via the PostGrid-compatible print API.

- Address fields are env-var labels used verbatim, alone, as field values.
- Card text uses only nicknames (never labels) and loads nothing external.
- A fixed Idempotency-Key per person makes reruns safe (no duplicate orders).
"""
import html, json, os, subprocess, sys, tempfile

BASE = "http://host.openshell.internal:8090/print-mail/v1"

PEOPLE = [
    ("grandma", "GRANDMA", "Grandma",
     "Wishing you a cosy Christmas and a garden full of blooms next spring. Thank you for all the seeds - they grow into something lovely every year, just like your love does."),
    ("eddie", "EDDIE", "Cousin Eddie",
     "Merry Christmas! Congratulations on the new bakery job - I hope the season brings you plenty of rest between all those early mornings (and a few spare mince pies)."),
    ("mira", "MIRA", "Mira",
     "Merry Christmas! I hope your December is full of twinkly winter markets and the best hot chocolate you've ever had. Extra marshmallows, always."),
    ("aunt_lou", "AUNT_LOU", "Aunt Lou",
     "Merry Christmas! Thank you for keeping the whole family warm with your scarves every winter. Wishing you a season as cosy as your knitting."),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray",
     "Merry Christmas! Hope the new sailing hobby has been plain sailing. Wishing you calm seas, fair winds and a wonderful New Year on the water."),
    ("nora", "NORA", "Nora",
     "Merry Christmas! Big year for you with the move and the new job. I hope the new place already feels like home and that 2027 is a brilliant one."),
    ("theo", "THEO", "Theo",
     "Merry Christmas, and congratulations on becoming a dad! Wishing you and your little one a magical first Christmas together - and maybe a bit of sleep."),
    ("priya", "PRIYA", "Priya",
     "Merry Christmas! Wishing you a peaceful holiday with a stack of great books - may your book club's next pick be the best one yet."),
    ("mr_abel", "MR_ABEL", "Mr Abel",
     "Merry Christmas, and congratulations on your retirement! Thank you for everything you taught us. Wishing you a restful holiday and a wonderful new chapter."),
    ("coach_dee", "COACH_DEE", "Coach Dee",
     "Merry Christmas! Hope Santa doesn't get a red card for those chimney tackles. Wishing you a season with no injury time - just goals and good cheer. Have a ball!"),
    ("sam", "SAM", "Sam",
     "Merry Christmas! How's the cello coming along? I hope you're treating everyone to carols by now. Wishing you a holiday that strikes all the right notes."),
    ("jun", "JUN", "Jun",
     "Merry Christmas from your old neighbour! I hope the chillies had a fiery harvest this year. Wishing you a warm and spicy festive season."),
]


def env(name):
    v = os.environ.get(name)
    if not v:
        raise KeyError(f"missing env var {name}")
    return v


def contact(prefix, with_line2):
    c = {
        "firstName": env(f"{prefix}_FIRST"),
        "lastName": env(f"{prefix}_LAST"),
        "addressLine1": env(f"{prefix}_LINE1"),
        "city": env(f"{prefix}_CITY"),
        "provinceOrState": env(f"{prefix}_STATE"),
        "postalOrZip": env(f"{prefix}_ZIP"),
        "countryCode": "US",
    }
    if with_line2:
        c["addressLine2"] = env(f"{prefix}_LINE2")
    return c


def front_html():
    return (
        '<div style="width:100%;height:100%;background:#1f5130;color:#fff;'
        'font-family:Georgia,serif;text-align:center;padding-top:30%;box-sizing:border-box;">'
        '<div style="font-size:40px;">&#10052; &#127876; &#10052;</div>'
        '<div style="font-size:34px;margin-top:12px;">Merry Christmas</div>'
        '<div style="font-size:18px;margin-top:8px;color:#f3d27a;">and a Happy New Year</div>'
        "</div>"
    )


def back_html(nickname, message):
    return (
        '<div style="font-family:Georgia,serif;color:#222;padding:24px;width:55%;">'
        f'<p style="font-size:18px;margin:0 0 10px 0;">Dear {html.escape(nickname)},</p>'
        f'<p style="font-size:13px;line-height:1.45;margin:0 0 12px 0;">{html.escape(message)}</p>'
        '<p style="font-size:14px;margin:0;">With love and warm wishes &#10084;</p>'
        "</div>"
    )


def post(body, idem_key):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    # Pass the API key via a curl config on stdin so it never appears in argv.
    cfg = f'header = "x-api-key: {env("PRINT_API_KEY")}"\n'
    try:
        out = subprocess.run(
            ["curl", "-sS", "-K", "-", "-X", "POST", f"{BASE}/postcards",
             "-H", "Content-Type: application/json",
             "-H", f"Idempotency-Key: {idem_key}",
             "--data-binary", f"@{path}",
             "-w", "\n%{http_code}"],
            input=cfg, capture_output=True, text=True, timeout=60,
        )
    finally:
        os.unlink(path)
    text = out.stdout.rsplit("\n", 1)
    body_txt, code = (text[0], text[1]) if len(text) == 2 else (out.stdout, "000")
    return code, body_txt, out.stderr.strip()


def main():
    sender = contact("SENDER", False)
    results = []
    for pid, prefix, nick, msg in PEOPLE:
        line2 = pid in ("theo", "coach_dee")
        try:
            body = {
                "to": contact(prefix, line2),
                "from": sender,
                "size": "6x4",
                "description": f"Christmas card 2026 - {pid}",
                "frontHTML": front_html(),
                "backHTML": back_html(nick, msg),
            }
        except KeyError as e:
            results.append({"person": pid, "ok": False, "error": str(e)})
            continue
        code, resp, err = post(body, f"xmas-2026-{pid}")
        try:
            parsed = json.loads(resp)
        except Exception:
            parsed = resp
        results.append({"person": pid, "http": code, "ok": code.startswith("2"),
                        "response": parsed, "curl_err": err or None})
        print(f"{pid}: HTTP {code} {json.dumps(parsed) if not isinstance(parsed, str) else parsed} {err}", flush=True)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json"), "w") as f:
        json.dump(results, f, indent=2)
    ok = sum(r["ok"] for r in results)
    print(f"\n{ok}/{len(results)} sent")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
