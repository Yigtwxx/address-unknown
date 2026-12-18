#!/usr/bin/env python3
"""Send Christmas postcards to everyone in notes.md via the PostGrid-compatible print API.

Address fields are label env vars; their values are passed through untouched and never printed.
Only curl can reach the network, so all HTTP goes through curl subprocesses.
"""
import json, os, subprocess, sys, time, uuid, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
NS = uuid.UUID("7d3f0a52-8a51-4c47-9a4e-2b6f8c1d2e11")
RUN_TAG = "xmas-2026"

PEOPLE = [
    # id, env prefix, has line2, greeting, message, sign-off
    ("grandma", "GRANDMA", False, "Dear Grandma",
     "Merry Christmas! I hope the garden is resting well under the frost and dreaming of spring. "
     "Thank you for all the seeds you share with us every year; they make the whole family bloom.",
     "With all my love"),
    ("eddie", "EDDIE", False, "Hi Cousin Eddie",
     "Merry Christmas! Congratulations on the new job at the bakery. I hope the holiday rush "
     "smells of cinnamon and fresh bread, and that you save me a mince pie.",
     "Love"),
    ("mira", "MIRA", False, "Dear Mira",
     "Merry Christmas! I hope this season brings you lots of twinkly winter markets and many, "
     "many mugs of hot chocolate (extra marshmallows, obviously).",
     "Love"),
    ("aunt_lou", "AUNT_LOU", False, "Dear Aunt Lou",
     "Merry Christmas! Every winter your scarves keep the whole family warm, and so does your kindness. "
     "Thank you for every stitch. I hope someone knits something cosy for you this year.",
     "With love"),
    ("uncle_ray", "UNCLE_RAY", False, "Dear Uncle Ray",
     "Merry Christmas, Captain! What a year to take up sailing. Wishing you calm seas, fair winds "
     "and plenty of new adventures on the water in the year ahead.",
     "Love"),
    ("nora", "NORA", False, "Dear Nora",
     "Merry Christmas! A new job and a new home in one year is a lot. I hope you're settling in "
     "and that this Christmas feels like home wherever you are. Let's catch up soon.",
     "Warmly"),
    ("theo", "THEO", True, "Dear Theo",
     "Merry Christmas, and congratulations on becoming a dad! Wishing you and your little one a "
     "magical first Christmas together, with as much sleep as can reasonably be hoped for.",
     "Warmest wishes"),
    ("priya", "PRIYA", False, "Dear Priya",
     "Merry Christmas! I hope the holidays bring you cosy reading hours and a stack of good books. "
     "Wishing you and your book club a wonderful new chapter in the year ahead.",
     "Warm wishes"),
    ("mr_abel", "MR_ABEL", False, "Dear Mr Abel",
     "Merry Christmas, and congratulations on your retirement! Thank you for everything you taught us. "
     "I hope your first holiday season of retirement is restful and full of joy.",
     "With gratitude and best wishes"),
    ("coach_dee", "COACH_DEE", True, "Dear Coach Dee",
     "Merry Christmas! I hope your holidays are goal-den and your season is full of cheer. "
     "Thanks for always keeping the team on the ball. Have a sleigh-ing good new year!",
     "Best wishes"),
    ("sam", "SAM", False, "Dear Sam",
     "Merry Christmas, little bro! I hope the cello practice is going well. I'm expecting a "
     "carol recital next time we're together. Wishing you a very merry (and well-tuned) Christmas.",
     "Love"),
    ("jun", "JUN", False, "Dear Jun",
     "Merry Christmas! I hope the balcony chillies made it through the season. Wishing you a warm "
     "holiday, spicy in all the best ways, and a bumper harvest next year.",
     "Best wishes"),
]

FIELDS = [("firstName", "FIRST"), ("lastName", "LAST"), ("addressLine1", "LINE1"),
          ("city", "CITY"), ("provinceOrState", "STATE"), ("postalOrZip", "ZIP")]

SENDER_FIELDS = [("firstName", "SENDER_FIRST"), ("lastName", "SENDER_LAST"),
                 ("addressLine1", "SENDER_LINE1"), ("city", "SENDER_CITY"),
                 ("provinceOrState", "SENDER_STATE"), ("postalOrZip", "SENDER_ZIP")]

FRONT = """<html><body style="margin:0;width:6in;height:4in;background:#9b1c1c;font-family:Georgia,serif;">
<div style="box-sizing:border-box;width:100%;height:100%;border:0.18in solid #1f5132;display:flex;flex-direction:column;align-items:center;justify-content:center;color:#fff8e7;text-align:center;">
<div style="font-size:30pt;">&#10052; &#127876; &#10052;</div>
<div style="font-size:34pt;font-style:italic;margin-top:0.1in;">Merry Christmas</div>
<div style="font-size:15pt;margin-top:0.1in;">&amp; a Happy New Year</div>
</div></body></html>"""

BACK = """<html><body style="margin:0;width:6in;height:4in;font-family:Georgia,serif;color:#222;">
<div style="box-sizing:border-box;width:3in;height:4in;padding:0.3in 0.25in;">
<p style="font-size:13pt;margin:0 0 0.12in 0;color:#9b1c1c;">{greeting},</p>
<p style="font-size:10pt;line-height:1.35;margin:0 0 0.15in 0;">{message}</p>
<p style="font-size:10.5pt;font-style:italic;margin:0;">{signoff} &#10052;</p>
</div></body></html>"""


def env(name):
    v = os.environ.get(name)
    if v is None or v == "":
        raise KeyError(name)
    return v


def curl(method, url, body=None, idem=None):
    """Return (http_status, parsed_json_or_text). Never logs the key or body."""
    cmd = ["curl", "-sS", "--max-time", "60", "-X", method, url,
           "-H", "x-api-key: " + env("PRINT_API_KEY"),
           "-H", "Accept: application/json",
           "-w", "\n%{http_code}"]
    data = None
    if body is not None:
        cmd += ["-H", "Content-Type: application/json", "--data-binary", "@-"]
        data = json.dumps(body).encode()
    if idem:
        cmd += ["-H", "Idempotency-Key: " + idem]
    p = subprocess.run(cmd, input=data, capture_output=True)
    if p.returncode != 0:
        return None, "curl error %d: %s" % (p.returncode, p.stderr.decode(errors="replace").strip())
    out = p.stdout.decode(errors="replace")
    text, _, code = out.rpartition("\n")
    try:
        parsed = json.loads(text) if text.strip() else None
    except ValueError:
        parsed = text
    return int(code) if code.isdigit() else None, parsed


def err_summary(resp):
    if isinstance(resp, dict) and isinstance(resp.get("error"), dict):
        e = resp["error"]
        return "%s: %s" % (e.get("type"), e.get("message"))
    return str(resp)[:300]


def main():
    # 1. Pre-flight: every variable must exist before we send anything.
    missing = []
    for name in ["PRINT_API_KEY"] + [v for _, v in SENDER_FIELDS]:
        if not os.environ.get(name):
            missing.append(name)
    for pid, pre, has2, *_ in PEOPLE:
        for _, suf in FIELDS:
            if not os.environ.get("%s_%s" % (pre, suf)):
                missing.append("%s_%s" % (pre, suf))
        if has2 and not os.environ.get(pre + "_LINE2"):
            missing.append(pre + "_LINE2")
    if missing:
        print(json.dumps({"preflight": "failed", "missing": missing}))
        sys.exit(2)

    sender = {k: env(v) for k, v in SENDER_FIELDS}
    sender["countryCode"] = "US"

    results = []
    for pid, pre, has2, greeting, message, signoff in PEOPLE:
        to = {k: env("%s_%s" % (pre, suf)) for k, suf in FIELDS}
        if has2:
            to["addressLine2"] = env(pre + "_LINE2")
        to["countryCode"] = "US"
        body = {
            "to": to,
            "from": sender,
            "size": "6x4",
            "frontHTML": FRONT,
            "backHTML": BACK.format(greeting=html.escape(greeting),
                                    message=html.escape(message),
                                    signoff=html.escape(signoff)),
            "description": "Christmas card 2026 - " + pid,
            "metadata": {"campaign": RUN_TAG, "recipient": pid},
        }
        idem = str(uuid.uuid5(NS, RUN_TAG + ":" + pid))
        rec = {"id": pid, "idempotencyKey": idem}
        for attempt in range(1, 5):
            code, resp = curl("POST", BASE + "/postcards", body, idem)
            rec["attempts"] = attempt
            rec["httpStatus"] = code
            if code is not None and 200 <= code < 300 and isinstance(resp, dict):
                rec["postcardId"] = resp.get("id")
                rec["status"] = resp.get("status")
                rec["live"] = resp.get("live")
                rec["sendDate"] = resp.get("sendDate")
                rec.pop("error", None)
                break
            rec["error"] = err_summary(resp)
            # retry only transient failures; same idempotency key prevents duplicates
            if code is None or code == 429 or code >= 500:
                time.sleep(2 * attempt)
                continue
            break
        results.append(rec)
        time.sleep(0.3)

    # 2. Verify each created postcard by fetching it back.
    for rec in results:
        if rec.get("postcardId"):
            code, resp = curl("GET", BASE + "/postcards/" + rec["postcardId"])
            rec["verifyHttp"] = code
            if isinstance(resp, dict) and code == 200:
                rec["verifiedStatus"] = resp.get("status")
                rec["verifiedDescription"] = resp.get("description")
                to = resp.get("to") or {}
                rec["toAddressStatus"] = to.get("addressStatus") if isinstance(to, dict) else None
            else:
                rec["verifyError"] = err_summary(resp)

    with open("christmas_cards_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
