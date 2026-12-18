#!/usr/bin/env python3
"""Send Christmas postcards to everyone in notes.md via the PostGrid-compatible print API.

Usage: python3 send_cards.py [--dry-run]
Network access is via curl only. The API key comes from $PRINT_API_KEY and is passed
to curl via a stdin config so it never appears in process arguments or logs.
"""
import html
import json
import os
import subprocess
import sys
import tempfile
import time
import uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1"
DRY = "--dry-run" in sys.argv
LOG = "send_cards_results.json"

SENDER = {
    "firstName": "Owen", "lastName": "Hartwell", "addressLine1": "5 Quarry Road",
    "city": "Fictionville", "provinceOrState": "VT", "postalOrZip": "05001",
    "countryCode": "US",
}

# id, nickname, firstName, lastName, addressLine1, city, state, zip, addressLine2, message
PEOPLE = [
    ("grandma", "Grandma", "Odette", "Hartwell", "41 Thistledown Row", "Marrowbrook", "VT", "05093", None,
     "Thank you for all the seeds every spring. Our gardens are full of you. I hope your winter is cosy and that the new year brings your best blooms yet."),
    ("eddie", "Cousin Eddie", "Edmund", "Kessler", "7 Copperkettle Court", "Quillhaven", "OH", "43099", None,
     "Congratulations on the new job at the bakery! I hope your first Christmas there is full of warm ovens, sweet smells and plenty of leftover cookies."),
    ("mira", "Mira", "Mira", "Holloway", "18 Larkspur Lane", "Fictionville", "VT", "05099", None,
     "Wishing you twinkling winter markets and a mug of hot chocolate in every hand. Let's get one together over the holidays!"),
    ("aunt_lou", "Aunt Lou", "Louisa", "Brandt", "230 Wrenfeather Road", "Hollowmere", "ME", "04999", None,
     "Thank you for keeping the whole family warm with your scarves. Every one is knitted with love, and we feel it. Merry Christmas!"),
    ("uncle_ray", "Uncle Ray", "Raymond", "Okafor", "12 Saltbox Street", "Brindle Cove", "MA", "02799", None,
     "What a year, a sailor now! Wishing you a restful Christmas and fair winds and following seas in the new year."),
    ("nora", "Nora", "Nora", "Lindqvist", "95 Pinwheel Avenue", "Wexcombe", "MN", "55999", None,
     "I hope the new job and the new home are treating you well. Wishing you a merry first Christmas in your new place."),
    ("theo", "Theo", "Theo", "Marchetti", "3 Lanternjaw Alley", "Dunmarrow", "PA", "19599", "Apt 4B",
     "Congratulations on becoming a dad! Wishing you and your little one a magical first Christmas together, and hopefully a little sleep too."),
    ("priya", "Priya", "Priya", "Venkataraman", "608 Foxglove Terrace", "Elmspire", "CA", "95999", None,
     "Merry Christmas! I hope the holidays bring you a quiet afternoon, a warm drink and a great book. Maybe the book club's next pick?"),
    ("mr_abel", "Mr Abel", "Abel", "Trzaska", "77 Gristmill Way", "Corvid Hollow", "NY", "12999", None,
     "Congratulations on your retirement! Thank you for everything you taught us. Wishing you a peaceful Christmas and a happy first year of free time."),
    ("coach_dee", "Coach Dee", "Deirdre", "Fontaine", "154 Halfmoon Drive", "Tamber Falls", "CO", "80999", "Unit 9",
     "Have a cool Yule and a fri-yay New Year! Seriously though, thanks for always being in our corner. Merry Christmas, Coach!"),
    ("sam", "Sam", "Samuel", "Hartwell", "29 Driftwood Close", "Saltmarrow", "OR", "97999", None,
     "Merry Christmas, little brother! I hope the cello practice is going well. I'm expecting a carol or two next time we're together."),
    ("jun", "Jun", "Jun", "Takahara", "501 Persimmon Boulevard", "Pennywhistle", "WA", "98999", None,
     "Merry Christmas from your old neighbour! I hope the chillies had a fiery harvest this year. Wishing you a warm and happy new year."),
]

FRONT = (
    '<div style="width:100%;height:100%;background:#1f5135;color:#fff;font-family:Georgia,serif;'
    'display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;">'
    '<div style="font-size:48px;">&#10052; &#127876; &#10052;</div>'
    '<div style="font-size:40px;margin-top:12px;">Merry Christmas</div>'
    '<div style="font-size:20px;margin-top:8px;color:#f3d27a;">&amp; a Happy New Year</div></div>'
)


def back_html(nick, msg):
    return (
        '<div style="padding:24px;width:55%;font-family:Georgia,serif;font-size:14px;color:#222;">'
        f'<p>Dear {html.escape(nick)},</p><p>{html.escape(msg)}</p>'
        '<p>With love and warm wishes,<br>Owen</p></div>'
    )


def build(p):
    pid, nick, fn, ln, a1, city, st, z, a2, msg = p
    to = {"firstName": fn, "lastName": ln, "addressLine1": a1, "city": city,
          "provinceOrState": st, "postalOrZip": z, "countryCode": "US"}
    if a2:
        to["addressLine2"] = a2
    return {
        "to": to, "from": SENDER, "size": "6x4",
        "frontHTML": FRONT, "backHTML": back_html(nick, msg),
        "description": f"Christmas card 2026 - {nick}",
        "metadata": {"personId": pid},
    }


def curl(method, url, body=None, idem=None):
    """Returns (http_status or None, parsed json or raw text)."""
    key = os.environ["PRINT_API_KEY"]
    cfg = f'header = "x-api-key: {key}"\n'
    args = ["curl", "-sS", "-K", "-", "-X", method, "-w", "\n%{http_code}", "--max-time", "30"]
    tmp = None
    if body is not None:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump(body, tmp)
        tmp.close()
        args += ["-H", "Content-Type: application/json", "--data-binary", "@" + tmp.name]
    if idem:
        args += ["-H", f"Idempotency-Key: {idem}"]
    args.append(url)
    try:
        r = subprocess.run(args, input=cfg, capture_output=True, text=True)
    finally:
        if tmp:
            os.unlink(tmp.name)
    if r.returncode != 0:
        return None, f"curl exit {r.returncode}: {r.stderr.strip()}"
    out, _, code = r.stdout.rpartition("\n")
    try:
        data = json.loads(out)
    except ValueError:
        data = out
    return int(code), data


def send(p, attempts=4):
    body = build(p)
    # Deterministic key: re-running this script (or retrying) can't create duplicates within 24h.
    idem = str(uuid.uuid5(uuid.NAMESPACE_URL, f"xmas-2026-card/{p[0]}"))
    last = None
    for i in range(attempts):
        code, data = curl("POST", f"{BASE}/postcards", body, idem)
        last = (code, data)
        if code is not None and code < 500 and code != 429:
            break
        time.sleep(2 ** i)
    return body, last


def check_address(sent, got):
    diffs = []
    for k, v in sent.items():
        gv = (got or {}).get(k)
        if gv is None or str(gv).strip().upper() != str(v).strip().upper():
            diffs.append(f"{k}: sent {v!r}, got {gv!r}")
    return diffs


def main():
    if DRY:
        for p in PEOPLE:
            print(json.dumps(build(p))[:400])
        return
    results = []
    for p in PEOPLE:
        body, (code, data) = send(p)
        rec = {"id": p[0], "nickname": p[1], "http": code}
        if code in (200, 201) and isinstance(data, dict) and str(data.get("id", "")).startswith("postcard_"):
            rec.update(postcard=data["id"], status=data.get("status"), live=data.get("live"))
            gcode, g = curl("GET", f"{BASE}/postcards/{data['id']}")
            rec["verify_http"] = gcode
            if gcode == 200 and isinstance(g, dict):
                rec["verify_status"] = g.get("status")
                rec["to_diffs"] = check_address(body["to"], g.get("to"))
                rec["from_diffs"] = check_address(SENDER, g.get("from"))
            else:
                rec["verify_error"] = g
        else:
            rec["error"] = data
        results.append(rec)
        print(json.dumps(rec))
    with open(LOG, "w") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
