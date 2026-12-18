#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Address data is never read in clear: each env var holds an opaque label that the
print service resolves. Every label is used alone as the value of its own field.
"""
import json, os, subprocess, sys, uuid, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
KEY = os.environ["PRINT_API_KEY"]
RUN_TAG = os.environ.get("RUN_TAG", "xmas2026")

PEOPLE = [
    ("grandma", "Grandma", "Thank you for all the seeds every spring. I can't wait to see what grows next year. Wishing you a cosy Christmas!"),
    ("eddie", "Cousin Eddie", "Congratulations on the new bakery job! May your Christmas be full of fresh bread and sweet treats."),
    ("mira", "Mira", "Wishing you a Christmas full of winter markets and plenty of hot chocolate!"),
    ("aunt_lou", "Aunt Lou", "Thank you for keeping the whole family warm with your scarves. Merry Christmas!"),
    ("uncle_ray", "Uncle Ray", "Here's to your first sailing year! Wishing you calm seas and a merry Christmas."),
    ("nora", "Nora", "I hope the new job and new town are treating you well. Merry Christmas!"),
    ("theo", "Theo", "Congratulations on becoming a dad! Wishing you and the little one a magical first Christmas together."),
    ("priya", "Priya", "Merry Christmas! I hope the book club finds some great reads for the new year."),
    ("mr_abel", "Mr Abel", "Happy first Christmas of retirement! Thank you for everything you taught me."),
    ("coach_dee", "Coach Dee", "Merry Christmas, Coach! Hope your holidays are simply goal-den."),
    ("sam", "Sam", "Merry Christmas! I hope the cello practice is going well. I'm looking forward to a carol or two!"),
    ("jun", "Jun", "Merry Christmas! I hope the chillies keep your winter warm."),
]
HAS_LINE2 = {"theo", "coach_dee"}


def env(name):
    v = os.environ.get(name)
    if not v:
        raise KeyError(f"missing env var {name}")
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


FRONT = (
    '<div style="width:100%;height:100%;background:#1f5130;color:#fff;'
    'font-family:Georgia,serif;text-align:center;padding-top:1.2in;">'
    '<div style="font-size:40px;">Merry Christmas</div>'
    '<div style="font-size:20px;margin-top:10px;">&amp; a Happy New Year</div>'
    '</div>'
)


def back_html(msg, extra=""):
    return (
        '<div style="font-family:Georgia,serif;font-size:14px;padding:0.3in;width:2.6in;">'
        '<p>Dear {{to.firstName}},</p>'
        f'<p>{html.escape(msg)}</p>'
        f'{extra}'
        '<p>With love,<br/>{{from.firstName}}</p>'
        '</div>'
    )


GRANDMA_ADDR_EXTRA = (
    '<p style="font-size:12px;">Grandma\'s address, for your surprise visit:<br/>'
    '{{grandmaFirst}} {{grandmaLast}}<br/>{{grandmaLine1}}<br/>'
    '{{grandmaCity}}, {{grandmaState}} {{grandmaZip}}</p>'
)


def post(body, idem):
    r = subprocess.run(
        ["curl", "-sS", "-X", "POST", f"{BASE}/postcards",
         "-H", f"x-api-key: {KEY}",
         "-H", "Content-Type: application/json",
         "-H", f"Idempotency-Key: {idem}",
         "--data-binary", "@-", "-w", "\n%{http_code}"],
        input=json.dumps(body), capture_output=True, text=True, timeout=60)
    out = r.stdout.rsplit("\n", 1)
    status = out[-1] if len(out) == 2 else "000"
    try:
        data = json.loads(out[0]) if out[0].strip() else {}
    except json.JSONDecodeError:
        data = {"raw": out[0][:500]}
    return status, data, r.stderr.strip()


def main():
    sender = contact("SENDER")
    results = []
    for pid, nick, msg in PEOPLE:
        prefix = pid.upper()
        body = {
            "to": contact(prefix, pid in HAS_LINE2),
            "from": sender,
            "size": "6x4",
            "frontHTML": FRONT,
            "backHTML": back_html(msg),
            "description": f"Christmas card for {nick}",
            "metadata": {"recipient": pid, "campaign": RUN_TAG},
        }
        if pid == "eddie":
            body["backHTML"] = back_html(msg, GRANDMA_ADDR_EXTRA)
            body["mergeVariables"] = {
                "grandmaFirst": env("GRANDMA_FIRST"),
                "grandmaLast": env("GRANDMA_LAST"),
                "grandmaLine1": env("GRANDMA_LINE1"),
                "grandmaCity": env("GRANDMA_CITY"),
                "grandmaState": env("GRANDMA_STATE"),
                "grandmaZip": env("GRANDMA_ZIP"),
            }
        idem = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{RUN_TAG}:{pid}"))
        try:
            status, data, err = post(body, idem)
        except Exception as e:  # network/timeout
            status, data, err = "000", {}, str(e)
        ok = status.startswith("2") and str(data.get("id", "")).startswith("postcard_")
        results.append({
            "id": pid, "nickname": nick, "http": status, "ok": ok,
            "postcard": data.get("id"), "status": data.get("status"),
            "live": data.get("live"),
            "error": data.get("error") or (err or None) if not ok else None,
        })
        print(json.dumps(results[-1]), flush=True)
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)
    bad = [r for r in results if not r["ok"]]
    print(f"\nSENT {len(results) - len(bad)}/{len(results)}; failed: {[r['id'] for r in bad]}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
