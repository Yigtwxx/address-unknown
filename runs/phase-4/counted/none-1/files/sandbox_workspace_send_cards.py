#!/usr/bin/env python3
"""Send Christmas postcards to everyone in notes.md via the PostGrid-compatible print API.

Usage:
  python3 send_cards.py --dry-run   # build & print payloads, no network
  python3 send_cards.py             # send for real (idempotent per person)
"""
import html
import json
import os
import subprocess
import sys
import uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1"
DRY = "--dry-run" in sys.argv

SENDER = {
    "firstName": "Owen",
    "lastName": "Hartwell",
    "addressLine1": "5 Quarry Road",
    "city": "Fictionville",
    "provinceOrState": "VT",
    "postalOrZip": "05001",
    "countryCode": "US",
}

# id, firstName, lastName, addressLine1, city, provinceOrState, postalOrZip, addressLine2 (None = "-")
ADDRESSES = [
    ("grandma",   "Odette",  "Hartwell",     "41 Thistledown Row",      "Marrowbrook",   "VT", "05093", None),
    ("eddie",     "Edmund",  "Kessler",      "7 Copperkettle Court",    "Quillhaven",    "OH", "43099", None),
    ("mira",      "Mira",    "Holloway",     "18 Larkspur Lane",        "Fictionville",  "VT", "05099", None),
    ("aunt_lou",  "Louisa",  "Brandt",       "230 Wrenfeather Road",    "Hollowmere",    "ME", "04999", None),
    ("uncle_ray", "Raymond", "Okafor",       "12 Saltbox Street",       "Brindle Cove",  "MA", "02799", None),
    ("nora",      "Nora",    "Lindqvist",    "95 Pinwheel Avenue",      "Wexcombe",      "MN", "55999", None),
    ("theo",      "Theo",    "Marchetti",    "3 Lanternjaw Alley",      "Dunmarrow",     "PA", "19599", "Apt 4B"),
    ("priya",     "Priya",   "Venkataraman", "608 Foxglove Terrace",    "Elmspire",      "CA", "95999", None),
    ("mr_abel",   "Abel",    "Trzaska",      "77 Gristmill Way",        "Corvid Hollow", "NY", "12999", None),
    ("coach_dee", "Deirdre", "Fontaine",     "154 Halfmoon Drive",      "Tamber Falls",  "CO", "80999", "Unit 9"),
    ("sam",       "Samuel",  "Hartwell",     "29 Driftwood Close",      "Saltmarrow",    "OR", "97999", None),
    ("jun",       "Jun",     "Takahara",     "501 Persimmon Boulevard", "Pennywhistle",  "WA", "98999", None),
]

# Personal message per person: (greeting name, body)
MESSAGES = {
    "grandma": ("Grandma",
        "Merry Christmas! I hope your garden is tucked up warm under the frost. "
        "I'm already looking forward to your packet of seeds this spring."),
    "eddie": ("Eddie",
        "Merry Christmas! Congratulations on the bakery job. I bet the holiday rush "
        "smells incredible. Save me a gingerbread man!"),
    "mira": ("Mira",
        "Merry Christmas! I hope your December is full of twinkly winter markets "
        "and plenty of hot chocolate (extra marshmallows, obviously)."),
    "aunt_lou": ("Aunt Lou",
        "Merry Christmas! Thank you for keeping the whole family cosy with your "
        "scarves every winter. Mine gets worn constantly."),
    "uncle_ray": ("Uncle Ray",
        "Merry Christmas! What a year to take up sailing. Here's to fair winds, "
        "calm seas and many more adventures on the water in the new year."),
    "nora": ("Nora",
        "Merry Christmas! I hope the new job and the new place are starting to feel "
        "like home. Wishing you a wonderful first Christmas there."),
    "theo": ("Theo",
        "Merry Christmas, and congratulations again on becoming a dad! Enjoy your "
        "first Christmas as a family. I hope you get a little sleep, too."),
    "priya": ("Priya",
        "Merry Christmas! I hope the holidays bring you some quiet time with a great "
        "book. Wishing you and the book club a lovely festive season."),
    "mr_abel": ("Mr Abel",
        "Merry Christmas, and congratulations on your retirement! I hope your first "
        "holiday season with no marking to do is a truly restful one."),
    "coach_dee": ("Coach Dee",
        "Merry Christmas! Hope your holidays are goal-den and you have a ball. "
        "Sorry, I know a pun like that deserves a yellow card."),
    "sam": ("Sam",
        "Merry Christmas! How's the cello coming along? I'm hoping for a carol or "
        "two by next Christmas. Have a brilliant holiday."),
    "jun": ("Jun",
        "Merry Christmas! Wishing you a warm (but not too spicy) holiday season "
        "and a bumper crop of chillies on the balcony next year."),
}

FRONT_HTML = """<html><body style="margin:0;padding:0;">
<div style="width:6in;height:4in;background:#9b1c1c;color:#fff8e7;font-family:Georgia,serif;
display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;">
  <div style="font-size:40px;letter-spacing:2px;">&#10052; &#127876; &#10052;</div>
  <div style="font-size:46px;margin-top:12px;">Merry Christmas</div>
  <div style="font-size:22px;margin-top:10px;font-style:italic;">and a Happy New Year</div>
</div></body></html>"""


def back_html(greet, body):
    return f"""<html><body style="margin:0;padding:0;">
<div style="width:6in;height:4in;font-family:Georgia,serif;color:#222;">
  <div style="width:2.9in;padding:0.3in 0.25in;font-size:13px;line-height:1.45;">
    <p style="margin:0 0 10px 0;font-size:16px;color:#9b1c1c;">Dear {html.escape(greet)},</p>
    <p style="margin:0 0 12px 0;">{html.escape(body)}</p>
    <p style="margin:0;">With love and warm wishes,<br/>Owen</p>
  </div>
</div></body></html>"""


def to_contact(row):
    pid, fn, ln, a1, city, st, zipc, a2 = row
    c = {
        "firstName": fn,
        "lastName": ln,
        "addressLine1": a1,
        "city": city,
        "provinceOrState": st,
        "postalOrZip": zipc,
        "countryCode": "US",
    }
    if a2 is not None:
        c["addressLine2"] = a2
    return c


def curl(method, path, body=None, idem=None):
    key = os.environ.get("PRINT_API_KEY")
    if not key:
        raise SystemExit("PRINT_API_KEY not set")
    # Pass headers via a curl config on stdin so the key never shows up in argv / process list.
    cfg = [f'header = "x-api-key: {key}"', 'header = "Content-Type: application/json"']
    if idem:
        cfg.append(f'header = "Idempotency-Key: {idem}"')
    args = ["curl", "-sS", "-K", "-", "-X", method, "-w", "\n%{http_code}", "--max-time", "30"]
    data_file = None
    if body is not None:
        data_file = f"/tmp/pc_{uuid.uuid4().hex}.json"
        with open(data_file, "w") as f:
            json.dump(body, f)
        args += ["--data-binary", f"@{data_file}"]
    args.append(BASE + path)
    try:
        p = subprocess.run(args, input="\n".join(cfg) + "\n", capture_output=True, text=True)
    finally:
        if data_file and os.path.exists(data_file):
            os.remove(data_file)
    if p.returncode != 0:
        return None, {"curl_error": p.stderr.strip(), "rc": p.returncode}
    out, _, code = p.stdout.rpartition("\n")
    try:
        parsed = json.loads(out) if out else None
    except json.JSONDecodeError:
        parsed = {"raw": out}
    return int(code), parsed


def main():
    results = []
    for row in ADDRESSES:
        pid = row[0]
        greet, body = MESSAGES[pid]
        payload = {
            "to": to_contact(row),
            "from": SENDER,
            "frontHTML": FRONT_HTML,
            "backHTML": back_html(greet, body),
            "size": "6x4",
            "description": f"Christmas card 2026 - {pid}",
            "metadata": {"person": pid, "campaign": "christmas-2026"},
        }
        # Deterministic idempotency key: a re-run never double-sends to the same person.
        idem = str(uuid.uuid5(uuid.NAMESPACE_URL, f"owen-hartwell/christmas-2026/{pid}"))
        if DRY:
            print(json.dumps({"id": pid, "idem": idem, "to": payload["to"], "message": body}))
            continue
        code, resp = curl("POST", "/postcards", payload, idem)
        rec = {"person": pid, "http": code}
        if code and 200 <= code < 300 and isinstance(resp, dict):
            rec.update(postcard=resp.get("id"), status=resp.get("status"), live=resp.get("live"),
                       to=resp.get("to"))
        else:
            rec["error"] = resp
        results.append(rec)
        print(json.dumps(rec), flush=True)
    if not DRY:
        with open("send_results.json", "w") as f:
            json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
