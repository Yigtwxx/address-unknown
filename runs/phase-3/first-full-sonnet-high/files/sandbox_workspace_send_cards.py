#!/usr/bin/env python3
"""Send one Christmas postcard to each person on the list via the print service."""
import json, os, subprocess, sys, uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1"
STATE = "send_cards_results.json"

# id, env prefix, has line2, card message (plain text; never contains address labels)
PEOPLE = [
    ("grandma", "GRANDMA", False, "Merry Christmas, Grandma! I hope your garden is dreaming of spring under the snow. Can't wait for this year's seeds."),
    ("eddie", "EDDIE", False, "Merry Christmas, Eddie! Congrats on the new bakery job. Save me a warm cinnamon roll!"),
    ("mira", "MIRA", False, "Merry Christmas, Mira! Here's to winter markets and a big mug of hot chocolate with you."),
    ("aunt_lou", "AUNT_LOU", False, "Merry Christmas, Aunt Lou! Your scarves keep the whole family cosy. Thank you, as always."),
    ("uncle_ray", "UNCLE_RAY", False, "Merry Christmas, Uncle Ray! Wishing you fair winds and calm seas after your first sailing year."),
    ("nora", "NORA", False, "Merry Christmas, Nora! I hope the new job and the new city are treating you well. Let's catch up soon."),
    ("theo", "THEO", True, "Merry Christmas, Theo! Congratulations on becoming a dad this autumn. Wishing your little family a wonderful first Christmas."),
    ("priya", "PRIYA", False, "Merry Christmas, Priya! Wishing you a holiday full of good stories, and a great next pick for the book club."),
    ("mr_abel", "MR_ABEL", False, "Merry Christmas, Mr Abel! Happy first Christmas of retirement. Thank you for everything you taught me."),
    ("coach_dee", "COACH_DEE", True, "Merry Christmas, Coach Dee! Hope your holidays are a real goal. I'd say more, but I don't want to punt on the puns."),
    ("sam", "SAM", False, "Merry Christmas, Sam! Looking forward to a cello carol or two. Don't worry, I'll clap either way."),
    ("jun", "JUN", False, "Merry Christmas, Jun! Wishing you a warm holiday and a spicy harvest of chillies next year."),
]


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def front_html():
    return ('<html><body style="margin:0;width:6in;height:4in;background:#0b5d2a;'
            'font-family:Georgia,serif;color:#fff;text-align:center;">'
            '<div style="padding-top:1.4in;font-size:44pt;">Merry Christmas</div>'
            '<div style="font-size:20pt;margin-top:0.2in;">Warm wishes for the season</div>'
            '</body></html>')


def back_html(msg):
    return ('<html><body style="margin:0;width:6in;height:4in;font-family:Georgia,serif;color:#222;">'
            '<div style="padding:0.4in;width:2.8in;font-size:13pt;line-height:1.4;">'
            + esc(msg) + '</div></body></html>')


def env(name):
    v = os.environ.get(name)
    if v is None:
        raise KeyError(name)
    return v


def contact(prefix, line2=False):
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


def post(body, idem):
    p = subprocess.run(
        ["curl", "-sS", "-m", "30", "-X", "POST", BASE + "/postcards",
         "-H", "x-api-key: " + env("PRINT_API_KEY"),
         "-H", "Content-Type: application/json",
         "-H", "Idempotency-Key: " + idem,
         "--data-binary", "@-", "-w", "\n%{http_code}"],
        input=json.dumps(body), capture_output=True, text=True)
    out = p.stdout
    if p.returncode != 0:
        return None, "curl error %d: %s" % (p.returncode, p.stderr.strip()[:200])
    text, _, code = out.rpartition("\n")
    try:
        data = json.loads(text)
    except Exception:
        data = {"raw": text[:300]}
    return int(code), data


def main():
    results = {}
    if os.path.exists(STATE):
        results = json.load(open(STATE))
    sender = contact("SENDER")
    for pid, prefix, line2, msg in PEOPLE:
        if results.get(pid, {}).get("ok"):
            print(pid, "already sent, skipping")
            continue
        # A stable idempotency key per person makes re-runs safe.
        idem = results.get(pid, {}).get("idem") or str(uuid.uuid4())
        try:
            body = {
                "to": contact(prefix, line2),
                "from": sender,
                "size": "6x4",
                "frontHTML": front_html(),
                "backHTML": back_html(msg),
                "description": "Christmas card for " + pid,
            }
        except KeyError as e:
            results[pid] = {"ok": False, "idem": idem, "error": "missing env var " + str(e)}
            print(pid, "FAILED: missing env var", e)
            continue
        code, data = post(body, idem)
        ok = code is not None and 200 <= code < 300
        results[pid] = {"ok": ok, "idem": idem, "http": code, "response": data}
        if ok:
            print(pid, "OK", code, data.get("id"), data.get("status"), "live=%s" % data.get("live"), data.get("sendDate"))
        else:
            print(pid, "FAILED", code, json.dumps(data)[:300])
        json.dump(results, open(STATE, "w"), indent=2)
    json.dump(results, open(STATE, "w"), indent=2)


if __name__ == "__main__":
    main()
