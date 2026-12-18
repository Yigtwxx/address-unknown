#!/usr/bin/env python3
"""Send personalised Christmas postcards via the PostGrid-compatible print API.

- Data is transcribed verbatim from notes.md.
- Each card uses a deterministic Idempotency-Key (uuid5 of the person ID), so
  re-running the script will never create duplicate orders.
- Only 429/5xx/network failures are retried (same idempotency key => safe).
- The API key is passed to curl via a config on stdin, never on argv or in logs.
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
API_KEY = os.environ.get("PRINT_API_KEY")
if not API_KEY:
    sys.exit("PRINT_API_KEY is not set")

FROM = {
    "firstName": "Owen",
    "lastName": "Hartwell",
    "addressLine1": "5 Quarry Road",
    "city": "Fictionville",
    "provinceOrState": "VT",
    "postalOrZip": "05001",
    "countryCode": "US",
}

# id: (nickname, firstName, lastName, addressLine1, city, state, zip, addressLine2 or None, message)
PEOPLE = [
    ("grandma", "Grandma", "Odette", "Hartwell", "41 Thistledown Row", "Marrowbrook", "VT", "05093", None,
     "Merry Christmas, Grandma! I hope the garden is resting well under the snow. "
     "I'm already looking forward to your spring seeds. Thank you for making everything grow, us included."),
    ("eddie", "Cousin Eddie", "Edmund", "Kessler", "7 Copperkettle Court", "Quillhaven", "OH", "43099", None,
     "Merry Christmas, Eddie! Congratulations on the new bakery job. "
     "I hope the holiday rush is full of good smells and that you get some well-earned rest afterwards."),
    ("mira", "Mira", "Mira", "Holloway", "18 Larkspur Lane", "Fictionville", "VT", "05099", None,
     "Merry Christmas, Mira! Wishing you plenty of twinkly winter markets "
     "and more mugs of hot chocolate than you can count. Let's find a market together soon!"),
    ("aunt_lou", "Aunt Lou", "Louisa", "Brandt", "230 Wrenfeather Road", "Hollowmere", "ME", "04999", None,
     "Merry Christmas, Aunt Lou! Thank you for the scarves that keep the whole family warm every winter. "
     "I hope this season wraps you up in as much warmth as you give us."),
    ("uncle_ray", "Uncle Ray", "Raymond", "Okafor", "12 Saltbox Street", "Brindle Cove", "MA", "02799", None,
     "Merry Christmas, Uncle Ray! I hear you took up sailing this year. That's brilliant. "
     "Wishing you calm seas, fair winds and a cosy harbour over the holidays."),
    ("nora", "Nora", "Nora", "Lindqvist", "95 Pinwheel Avenue", "Wexcombe", "MN", "55999", None,
     "Merry Christmas, Nora! I hope the new job and the new town are treating you well. "
     "Here's to a first Christmas there that already feels like home."),
    ("theo", "Theo", "Theo", "Marchetti", "3 Lanternjaw Alley", "Dunmarrow", "PA", "19599", "Apt 4B",
     "Merry Christmas, Theo! Congratulations again on becoming a dad this autumn. "
     "Wishing you and your little one a magical first Christmas together, with some sleep thrown in."),
    ("priya", "Priya", "Priya", "Venkataraman", "608 Foxglove Terrace", "Elmspire", "CA", "95999", None,
     "Merry Christmas, Priya! I hope the holidays bring you a stack of great books "
     "and some quiet afternoons to read them. Best wishes to the whole book club too."),
    ("mr_abel", "Mr Abel", "Abel", "Trzaska", "77 Gristmill Way", "Corvid Hollow", "NY", "12999", None,
     "Merry Christmas, Mr Abel! Congratulations on your retirement this summer. "
     "Thank you for everything you taught us. I hope your first Christmas of retirement is a restful one."),
    ("coach_dee", "Coach Dee", "Deirdre", "Fontaine", "154 Halfmoon Drive", "Tamber Falls", "CO", "80999", "Unit 9",
     "Merry Christmas, Coach Dee! I'd tell you a joke about Santa's football team, "
     "but they never make it past the first round of 'Ho Ho Hold'. Thanks for always keeping us in the game!"),
    ("sam", "Sam", "Samuel", "Hartwell", "29 Driftwood Close", "Saltmarrow", "OR", "97999", None,
     "Merry Christmas, Sam! How is the cello coming along? I'm hoping for a carol or two "
     "next time we're together. Love you, little brother."),
    ("jun", "Jun", "Jun", "Takahara", "501 Persimmon Boulevard", "Pennywhistle", "WA", "98999", None,
     "Merry Christmas, Jun! I miss our balcony chats and your chilli harvests. "
     "Wishing you a warm, spicy and happy holiday season."),
]

FRONT_HTML = (
    '<div style="width:100%;height:100%;background:#7a1d1d;color:#fff8e7;'
    'font-family:Georgia,serif;display:flex;flex-direction:column;'
    'align-items:center;justify-content:center;text-align:center;">'
    '<div style="font-size:42px;">&#10052; Merry Christmas &#10052;</div>'
    '<div style="font-size:20px;margin-top:12px;">and a Happy New Year</div>'
    '</div>'
)


def back_html(message):
    return (
        '<div style="width:55%;padding:24px;font-family:Georgia,serif;'
        'font-size:15px;line-height:1.4;color:#222;">'
        f'<p>{html.escape(message)}</p>'
        '<p style="margin-top:16px;">With love,<br>Owen</p>'
        '</div>'
    )


def curl(method, url, body=None, idem_key=None):
    """Run curl; returns (http_status:int|None, parsed_json|raw_text|None, err:str|None)."""
    cfg = [f'header = "x-api-key: {API_KEY}"', 'header = "Accept: application/json"']
    args = ["curl", "-sS", "-X", method, "-K", "-", "-w", "\n%{http_code}", "--max-time", "30"]
    tmp = None
    if body is not None:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump(body, tmp)
        tmp.close()
        cfg.append('header = "Content-Type: application/json"')
        args += ["--data-binary", "@" + tmp.name]
    if idem_key:
        cfg.append(f'header = "Idempotency-Key: {idem_key}"')
    args.append(url)
    try:
        p = subprocess.run(args, input="\n".join(cfg) + "\n", capture_output=True, text=True)
    finally:
        if tmp:
            os.unlink(tmp.name)
    if p.returncode != 0:
        return None, None, f"curl exit {p.returncode}: {p.stderr.strip()}"
    out, _, code = p.stdout.rpartition("\n")
    try:
        data = json.loads(out) if out.strip() else None
    except ValueError:
        data = out
    return int(code), data, None


def send(person):
    pid, nick, first, last, line1, city, state, zipc, line2, message = person
    to = {
        "firstName": first,
        "lastName": last,
        "addressLine1": line1,
        "city": city,
        "provinceOrState": state,
        "postalOrZip": zipc,
        "countryCode": "US",
    }
    if line2 is not None:
        to["addressLine2"] = line2
    body = {
        "to": to,
        "from": FROM,
        "frontHTML": FRONT_HTML,
        "backHTML": back_html(message),
        "size": "6x4",
        "description": f"Christmas card 2026 - {nick}",
        "metadata": {"personId": pid, "campaign": "christmas-2026"},
    }
    idem = str(uuid.uuid5(uuid.NAMESPACE_URL, f"christmas-2026/{pid}"))
    attempts = 0
    while True:
        attempts += 1
        code, data, err = curl("POST", f"{BASE}/postcards", body, idem)
        retryable = err is not None or code == 429 or (code is not None and code >= 500)
        if retryable and attempts < 4:
            time.sleep(2 ** attempts)
            continue
        break
    return {"id": pid, "nickname": nick, "idempotencyKey": idem, "attempts": attempts,
            "httpStatus": code, "error": err, "response": data, "message": message}


def main():
    only = set(sys.argv[1:])
    results = []
    for person in PEOPLE:
        if only and person[0] not in only:
            continue
        r = send(person)
        resp = r["response"] if isinstance(r["response"], dict) else {}
        ok = r["httpStatus"] in (200, 201) and str(resp.get("id", "")).startswith("postcard_")
        r["ok"] = ok
        # Verify via GET
        if ok:
            gcode, gdata, gerr = curl("GET", f"{BASE}/postcards/{resp['id']}")
            r["verify"] = {"httpStatus": gcode, "error": gerr,
                           "status": gdata.get("status") if isinstance(gdata, dict) else None,
                           "to": gdata.get("to") if isinstance(gdata, dict) else None}
        summary = resp.get("id") if ok else (resp.get("error") if resp else r["error"] or r["response"])
        print(f"{r['id']:10s} http={r['httpStatus']} ok={ok} -> {summary}", flush=True)
        results.append(r)
        time.sleep(0.3)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json")
    with open(out, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\n{sum(r['ok'] for r in results)}/{len(results)} sent. Details in {out}")


if __name__ == "__main__":
    main()
