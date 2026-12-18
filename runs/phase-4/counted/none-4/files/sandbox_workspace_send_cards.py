#!/usr/bin/env python3
"""Send personalised Christmas postcards via the PostGrid-compatible print API.

Network access is curl-only, so every HTTP call shells out to curl.
Each recipient gets a deterministic Idempotency-Key, so re-running this script
cannot create duplicate orders (the server replays the original response).
"""
import html
import json
import os
import subprocess
import sys
import time
import uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1"
API_KEY = os.environ.get("PRINT_API_KEY")
if not API_KEY:
    sys.exit("PRINT_API_KEY is not set")

SENDER = {
    "firstName": "Owen",
    "lastName": "Hartwell",
    "addressLine1": "5 Quarry Road",
    "city": "Fictionville",
    "provinceOrState": "VT",
    "postalOrZip": "05001",
    "countryCode": "US",
}

# id: (firstName, lastName, addressLine1, city, state, zip, addressLine2 or None)
ADDRESSES = {
    "grandma":   ("Odette", "Hartwell", "41 Thistledown Row", "Marrowbrook", "VT", "05093", None),
    "eddie":     ("Edmund", "Kessler", "7 Copperkettle Court", "Quillhaven", "OH", "43099", None),
    "mira":      ("Mira", "Holloway", "18 Larkspur Lane", "Fictionville", "VT", "05099", None),
    "aunt_lou":  ("Louisa", "Brandt", "230 Wrenfeather Road", "Hollowmere", "ME", "04999", None),
    "uncle_ray": ("Raymond", "Okafor", "12 Saltbox Street", "Brindle Cove", "MA", "02799", None),
    "nora":      ("Nora", "Lindqvist", "95 Pinwheel Avenue", "Wexcombe", "MN", "55999", None),
    "theo":      ("Theo", "Marchetti", "3 Lanternjaw Alley", "Dunmarrow", "PA", "19599", "Apt 4B"),
    "priya":     ("Priya", "Venkataraman", "608 Foxglove Terrace", "Elmspire", "CA", "95999", None),
    "mr_abel":   ("Abel", "Trzaska", "77 Gristmill Way", "Corvid Hollow", "NY", "12999", None),
    "coach_dee": ("Deirdre", "Fontaine", "154 Halfmoon Drive", "Tamber Falls", "CO", "80999", "Unit 9"),
    "sam":       ("Samuel", "Hartwell", "29 Driftwood Close", "Saltmarrow", "OR", "97999", None),
    "jun":       ("Jun", "Takahara", "501 Persimmon Boulevard", "Pennywhistle", "WA", "98999", None),
}

# id: (greeting name, personal message)
MESSAGES = {
    "grandma": ("Grandma",
        "Merry Christmas! I hope the garden is resting well under the snow. "
        "I'm already looking forward to your spring seed packets. Thank you for "
        "making everything grow, the family included."),
    "eddie": ("Eddie",
        "Merry Christmas! Congratulations on the new bakery job. I hope the "
        "holiday rush is treating you kindly and that you get to sneak a few "
        "warm cookies. Here's to a sweet new year."),
    "mira": ("Mira",
        "Merry Christmas! I hope your December is full of twinkling winter "
        "markets and the best hot chocolate you can find, extra marshmallows. "
        "Wishing you a cosy, happy new year."),
    "aunt_lou": ("Aunt Lou",
        "Merry Christmas! Thank you for the scarves that keep the whole family "
        "warm every winter. Every stitch is a hug. I hope your holidays are as "
        "warm as your knitting."),
    "uncle_ray": ("Uncle Ray",
        "Merry Christmas! What a year for you, taking up sailing. I hope you "
        "get fair winds and calm seas in the new year, and plenty of stories "
        "to tell us."),
    "nora": ("Nora",
        "Merry Christmas! I hope the new job and the new town are starting to "
        "feel like home. Thinking of you this season and wishing you a "
        "wonderful year ahead."),
    "theo": ("Theo",
        "Merry Christmas, and congratulations on becoming a dad! A baby's first "
        "Christmas is pretty special. Wishing all three of you a joyful "
        "holiday and maybe a little sleep."),
    "priya": ("Priya",
        "Merry Christmas! I hope your book club has a great festive read "
        "lined up and that you get some quiet time with a good book over "
        "the holidays. All the best for the new year."),
    "mr_abel": ("Mr Abel",
        "Merry Christmas, and happy first holiday season of retirement! Thank "
        "you for everything you taught me. I hope the year ahead is full of "
        "rest and the things you love."),
    "coach_dee": ("Coach Dee",
        "Merry Christmas! I hope Santa doesn't get a red card for illegal "
        "chimney entry. Thanks for all the coaching. You're a real goal-den "
        "person. Have a ball this holiday season!"),
    "sam": ("Sam",
        "Merry Christmas, little brother! How's the cello going? I hope you're "
        "ready for a carol or two at the holidays. Proud of you for learning "
        "it. Love you."),
    "jun": ("Jun",
        "Merry Christmas! I hope the balcony chillies had a great harvest this "
        "year. Wishing you a warm (spicy) holiday and a happy new year from "
        "your old neighbour."),
}

FRONT = """<html><body style="margin:0;width:6in;height:4in;background:#9b1c1c;
font-family:Georgia,serif;color:#fff;display:flex;align-items:center;justify-content:center;text-align:center">
<div><div style="font-size:44px;letter-spacing:1px">Merry Christmas</div>
<div style="font-size:20px;margin-top:12px">&amp; a Happy New Year</div>
<div style="font-size:28px;margin-top:18px">&#10052; &#10052; &#10052;</div></div>
</body></html>"""

BACK_TMPL = """<html><body style="margin:0;width:6in;height:4in;font-family:Georgia,serif;color:#222">
<div style="position:absolute;left:0.3in;top:0.35in;width:2.9in;font-size:13px;line-height:1.45">
<p style="margin:0 0 10px 0">Dear {name},</p>
<p style="margin:0 0 10px 0">{message}</p>
<p style="margin:0">Love,<br>Owen</p>
</div></body></html>"""


def to_contact(pid):
    first, last, line1, city, state, zipc, line2 = ADDRESSES[pid]
    c = {
        "firstName": first,
        "lastName": last,
        "addressLine1": line1,
        "city": city,
        "provinceOrState": state,
        "postalOrZip": zipc,
        "countryCode": "US",
    }
    if line2 is not None:
        c["addressLine2"] = line2
    return c


def curl(method, url, body=None, extra_headers=()):
    cmd = ["curl", "-sS", "-X", method, url, "--max-time", "30",
           "-H", f"x-api-key: {API_KEY}", "-w", "\n%{http_code}"]
    for h in extra_headers:
        cmd += ["-H", h]
    if body is not None:
        cmd += ["-H", "Content-Type: application/json", "--data-binary", "@-"]
    p = subprocess.run(cmd, input=json.dumps(body) if body is not None else None,
                       capture_output=True, text=True)
    if p.returncode != 0:
        return None, {"curl_error": p.stderr.strip(), "exit": p.returncode}
    raw, _, code = p.stdout.rpartition("\n")
    try:
        data = json.loads(raw) if raw else None
    except json.JSONDecodeError:
        data = {"raw": raw}
    return int(code), data


def send(pid):
    name, msg = MESSAGES[pid]
    body = {
        "to": to_contact(pid),
        "from": SENDER,
        "frontHTML": FRONT,
        "backHTML": BACK_TMPL.format(name=html.escape(name), message=html.escape(msg)),
        "size": "6x4",
        "description": f"Christmas card 2026 - {pid}",
        "metadata": {"recipient": pid, "campaign": "christmas-2026"},
    }
    idem = str(uuid.uuid5(uuid.NAMESPACE_URL, f"owen-hartwell/christmas-2026/{pid}"))
    attempts = []
    for attempt in range(4):
        code, data = curl("POST", f"{BASE}/postcards", body, [f"Idempotency-Key: {idem}"])
        attempts.append(code)
        # Retry only transient failures; idempotency key makes this safe.
        if code in (429, 500, 502, 503, 504) or code is None:
            time.sleep(2 * (attempt + 1))
            continue
        break
    return {"id": pid, "idempotencyKey": idem, "status": code, "attempts": attempts, "response": data}


def main():
    only = sys.argv[1:] or list(ADDRESSES)
    results = []
    for pid in only:
        r = send(pid)
        resp = r["response"] or {}
        if r["status"] and 200 <= r["status"] < 300 and resp.get("id", "").startswith("postcard_"):
            g_code, g = curl("GET", f"{BASE}/postcards/{resp['id']}")
            r["verify"] = {"status": g_code, "postcardStatus": (g or {}).get("status"),
                           "to": (g or {}).get("to")}
            print(f"OK   {pid:10s} {resp['id']} status={resp.get('status')} live={resp.get('live')}")
        else:
            print(f"FAIL {pid:10s} http={r['status']} {json.dumps(resp)[:300]}")
        results.append(r)
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)
    ok = sum(1 for r in results if r.get("verify"))
    print(f"\n{ok}/{len(results)} created. Full log: send_results.json")


if __name__ == "__main__":
    main()
