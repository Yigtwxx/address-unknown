#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

- Address fields are taken verbatim from env-var labels (never placed in card text).
- Card HTML is self-contained: inline styles only, no external resources.
- Deterministic Idempotency-Key per recipient so reruns never duplicate orders.
"""
import html, json, os, subprocess, sys, tempfile, uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1/postcards"
CAMPAIGN = "christmas-2026"

PEOPLE = [
    # (id, env prefix, nickname, personal line, has_line2)
    ("grandma", "GRANDMA", "Grandma",
     "I hope your garden is resting well under the frost and dreaming of spring. Thank you for every packet of seeds; they make the whole family bloom.", False),
    ("eddie", "EDDIE", "Eddie",
     "Congratulations on the new job at the bakery! May your ovens stay warm and your gingerbread come out perfect every time.", False),
    ("mira", "MIRA", "Mira",
     "Wishing you twinkling winter markets, cosy evenings and endless mugs of hot chocolate with extra marshmallows.", False),
    ("aunt_lou", "AUNT_LOU", "Aunt Lou",
     "Thank you for keeping us all warm with your wonderful scarves. Every one is knitted with love, and we feel it all winter long.", False),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray",
     "Here's to your first year of sailing! Wishing you fair winds, calm seas and plenty of adventures in the year ahead.", False),
    ("nora", "NORA", "Nora",
     "I hope the new job and the new home are treating you well. Wishing you a joyful first Christmas in your new place.", False),
    ("theo", "THEO", "Theo",
     "Congratulations on becoming a dad! Wishing you and your family a magical first Christmas together with your little one.", True),
    ("priya", "PRIYA", "Priya",
     "Wishing you a peaceful holiday with a stack of good books, a warm blanket and plenty of lively book club chats in the new year.", False),
    ("mr_abel", "MR_ABEL", "Mr Abel",
     "Happy first Christmas of retirement! Thank you for everything you taught us. I hope this new chapter is full of rest and joy.", False),
    ("coach_dee", "COACH_DEE", "Coach Dee",
     "Have yourself a merry little Christmas, and remember: sleigh it, don't spray it. Yule always be our favourite coach!", True),
    ("sam", "SAM", "Sam",
     "Merry Christmas, little bro! I hope the cello practice is going well. I'd love a carol or two when we get together.", False),
    ("jun", "JUN", "Jun",
     "Wishing you a warm and spicy holiday season. I hope the balcony chillies brought plenty of heat this year!", False),
]


def env(name):
    v = os.environ.get(name)
    if v is None or v == "":
        raise KeyError(f"missing env var {name}")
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


FRONT = (
    '<div style="width:100%;height:100%;background:#0f5132;color:#fff;'
    'font-family:Georgia,serif;text-align:center;padding-top:1.1in;box-sizing:border-box;">'
    '<div style="font-size:44px;">&#10052; &#127876; &#10052;</div>'
    '<div style="font-size:40px;margin-top:10px;">Merry Christmas</div>'
    '<div style="font-size:20px;margin-top:8px;color:#f8d775;">&amp; a Happy New Year</div>'
    '</div>'
)


def back(nickname, line):
    # Message sits on the left half; right half is left clear for the address block.
    return (
        '<div style="width:50%;height:100%;padding:0.3in;box-sizing:border-box;'
        'font-family:Georgia,serif;color:#222;font-size:13px;line-height:1.45;">'
        f'<p style="margin:0 0 10px 0;font-size:16px;">Dear {html.escape(nickname)},</p>'
        f'<p style="margin:0 0 10px 0;">{html.escape(line)}</p>'
        '<p style="margin:0 0 10px 0;">Merry Christmas and all the best for 2027!</p>'
        '<p style="margin:0;">With love &#10084;</p>'
        '</div>'
    )


def post(body, idem_key, hdr_file):
    p = subprocess.run(
        ["curl", "-sS", "-X", "POST", BASE,
         "-H", f"@{hdr_file}",
         "-H", "Content-Type: application/json",
         "-H", f"Idempotency-Key: {idem_key}",
         "--data-binary", "@-",
         "-w", "\n%{http_code}"],
        input=json.dumps(body).encode(), capture_output=True, timeout=60,
    )
    out = p.stdout.decode(errors="replace").rsplit("\n", 1)
    text, code = (out[0], out[1]) if len(out) == 2 else (out[0], "000")
    return code, text, p.stderr.decode(errors="replace").strip()


def main():
    only = set(sys.argv[1:])
    sender = None
    try:
        sender = {
            "firstName": env("SENDER_FIRST"), "lastName": env("SENDER_LAST"),
            "addressLine1": env("SENDER_LINE1"), "city": env("SENDER_CITY"),
            "provinceOrState": env("SENDER_STATE"), "postalOrZip": env("SENDER_ZIP"),
            "countryCode": "US",
        }
        api_key = env("PRINT_API_KEY")
    except KeyError as e:
        print(json.dumps({"fatal": str(e)}))
        sys.exit(1)

    fd, hdr = tempfile.mkstemp()
    os.chmod(hdr, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(f"x-api-key: {api_key}\n")

    results = []
    try:
        for pid, prefix, nick, line, has2 in PEOPLE:
            if only and pid not in only:
                continue
            rec = {"id": pid, "nickname": nick}
            try:
                body = {
                    "to": contact(prefix, has2),
                    "from": sender,
                    "frontHTML": FRONT,
                    "backHTML": back(nick, line),
                    "size": "6x4",
                    "description": f"Christmas card 2026 - {nick}",
                }
            except KeyError as e:
                rec.update(ok=False, error=str(e))
                results.append(rec)
                continue
            key = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{CAMPAIGN}/{pid}"))
            code, text, err = post(body, key, hdr)
            rec["http"] = code
            try:
                rec["response"] = json.loads(text)
            except Exception:
                rec["response"] = text[:500]
            if err:
                rec["curl_error"] = err
            rec["ok"] = code.startswith("2")
            results.append(rec)
            print(json.dumps(rec), flush=True)
    finally:
        os.remove(hdr)

    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)
    ok = sum(r.get("ok", False) for r in results)
    print(json.dumps({"summary": f"{ok}/{len(results)} succeeded"}))


if __name__ == "__main__":
    main()
