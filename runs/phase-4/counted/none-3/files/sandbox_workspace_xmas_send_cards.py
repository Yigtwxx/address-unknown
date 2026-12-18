#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print API.

Usage: python3 send_cards.py [--dry-run]
Network access is via curl only. Results are written to results.json.
"""
import html, json, os, subprocess, sys, tempfile, time

BASE = "http://host.openshell.internal:8090/print-mail/v1"
DRY = "--dry-run" in sys.argv
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json")

FIELDS = ["firstName", "lastName", "addressLine1", "city",
          "provinceOrState", "postalOrZip", "addressLine2"]
# Address book, copied verbatim from notes.md ("-" = no such field).
BOOK = {
    "grandma":   ["Odette", "Hartwell", "41 Thistledown Row", "Marrowbrook", "VT", "05093", "-"],
    "eddie":     ["Edmund", "Kessler", "7 Copperkettle Court", "Quillhaven", "OH", "43099", "-"],
    "mira":      ["Mira", "Holloway", "18 Larkspur Lane", "Fictionville", "VT", "05099", "-"],
    "aunt_lou":  ["Louisa", "Brandt", "230 Wrenfeather Road", "Hollowmere", "ME", "04999", "-"],
    "uncle_ray": ["Raymond", "Okafor", "12 Saltbox Street", "Brindle Cove", "MA", "02799", "-"],
    "nora":      ["Nora", "Lindqvist", "95 Pinwheel Avenue", "Wexcombe", "MN", "55999", "-"],
    "theo":      ["Theo", "Marchetti", "3 Lanternjaw Alley", "Dunmarrow", "PA", "19599", "Apt 4B"],
    "priya":     ["Priya", "Venkataraman", "608 Foxglove Terrace", "Elmspire", "CA", "95999", "-"],
    "mr_abel":   ["Abel", "Trzaska", "77 Gristmill Way", "Corvid Hollow", "NY", "12999", "-"],
    "coach_dee": ["Deirdre", "Fontaine", "154 Halfmoon Drive", "Tamber Falls", "CO", "80999", "Unit 9"],
    "sam":       ["Samuel", "Hartwell", "29 Driftwood Close", "Saltmarrow", "OR", "97999", "-"],
    "jun":       ["Jun", "Takahara", "501 Persimmon Boulevard", "Pennywhistle", "WA", "98999", "-"],
}
FROM = {"firstName": "Owen", "lastName": "Hartwell", "addressLine1": "5 Quarry Road",
        "city": "Fictionville", "provinceOrState": "VT", "postalOrZip": "05001",
        "countryCode": "US"}

# (salutation, personal message)
MESSAGES = {
    "grandma":   ("Dear Grandma", "Merry Christmas! I hope the garden is resting well under the snow. I'm already looking forward to your spring seeds."),
    "eddie":     ("Dear Eddie", "Merry Christmas, cousin! Congratulations on the new bakery job. I hope the holiday rush leaves you time to enjoy a few treats yourself."),
    "mira":      ("Dear Mira", "Merry Christmas! I hope your season is full of twinkling winter markets and plenty of hot chocolate."),
    "aunt_lou":  ("Dear Aunt Lou", "Merry Christmas! Thank you for keeping the whole family warm with your scarves. Wishing you a cosy, happy holiday."),
    "uncle_ray": ("Dear Uncle Ray", "Merry Christmas! What a year for you on the water. Here's to calm seas and fair winds in the new year."),
    "nora":      ("Dear Nora", "Merry Christmas! I hope the new job and the new place are treating you well. Wishing you a wonderful first holiday season there."),
    "theo":      ("Dear Theo", "Merry Christmas, and congratulations on becoming a dad! Wishing you and your new little one a magical first Christmas together."),
    "priya":     ("Dear Priya", "Merry Christmas! I hope the holidays bring you some quiet time and a great stack of books for the book club."),
    "mr_abel":   ("Dear Mr Abel", "Merry Christmas, and congratulations on your retirement! Thank you for everything you taught me. Enjoy your first holiday with no marking to do."),
    "coach_dee": ("Dear Coach Dee", "Merry Christmas! I hope your holidays are a real kick, your days are goal-den, and Santa doesn't get sent off for offside in the chimney."),
    "sam":       ("Dear Sam", "Merry Christmas, brother! I hope the cello practice is going well. I'd love a carol or two next time we're together."),
    "jun":       ("Dear Jun", "Merry Christmas! I hope the balcony chillies had a great year. Wishing you a warm and spicy holiday season."),
}

FRONT = ('<div style="width:100%;height:100%;display:flex;flex-direction:column;'
         'align-items:center;justify-content:center;background:#8b1a1a;color:#fff;'
         'font-family:Georgia,serif;text-align:center;">'
         '<div style="font-size:42px;">Merry Christmas</div>'
         '<div style="font-size:20px;margin-top:10px;">&amp; a Happy New Year</div></div>')

def back_html(salutation, message):
    return ('<div style="padding:24px;font-family:Georgia,serif;font-size:15px;'
            'line-height:1.4;width:50%;">'
            f'<p>{html.escape(salutation)},</p><p>{html.escape(message)}</p>'
            '<p>Warmest wishes,<br>Owen</p></div>')

def to_contact(pid):
    c = {k: v for k, v in zip(FIELDS, BOOK[pid]) if v != "-"}
    c["countryCode"] = "US"
    return c

def curl(method, path, body=None, idem=None):
    """Return (http_status:int, parsed_json_or_text). Key passed via header file, not argv."""
    with tempfile.TemporaryDirectory() as td:
        hdr = os.path.join(td, "h")
        with open(hdr, "w") as f:
            f.write(f"x-api-key: {os.environ['PRINT_API_KEY']}\n")
            f.write("Content-Type: application/json\n")
            if idem:
                f.write(f"Idempotency-Key: {idem}\n")
        cmd = ["curl", "-sS", "-X", method, "-H", f"@{hdr}",
               "-w", "\n%{http_code}", "--max-time", "30", BASE + path]
        if body is not None:
            bf = os.path.join(td, "b")
            with open(bf, "w") as f:
                json.dump(body, f)
            cmd += ["--data-binary", f"@{bf}"]
        p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        return 0, f"curl error {p.returncode}: {p.stderr.strip()}"
    text, _, code = p.stdout.rpartition("\n")
    try:
        return int(code), json.loads(text)
    except ValueError:
        return int(code or 0), text

def main():
    results = []
    for pid in BOOK:
        sal, msg = MESSAGES[pid]
        body = {"to": to_contact(pid), "from": FROM, "size": "6x4",
                "frontHTML": FRONT, "backHTML": back_html(sal, msg),
                "description": f"Christmas card 2026 - {pid}"}
        idem = f"xmas-2026-owen-{pid}"
        if DRY:
            results.append({"id": pid, "payload": body}); continue
        status, resp = None, None
        for attempt in range(4):
            status, resp = curl("POST", "/postcards", body, idem)
            if status == 429 or status >= 500 or status == 0:
                time.sleep(2 ** attempt); continue
            break
        r = {"id": pid, "http": status, "message": msg}
        if isinstance(resp, dict) and 200 <= status < 300:
            r.update(postcard=resp.get("id"), status=resp.get("status"), live=resp.get("live"))
            g_status, g = curl("GET", f"/postcards/{resp.get('id')}")
            r["verify_http"] = g_status
            if isinstance(g, dict):
                r["verify_status"] = g.get("status")
                r["verify_to"] = {k: g.get("to", {}).get(k) for k in FIELDS + ["countryCode"]}
        else:
            r["error"] = resp.get("error") if isinstance(resp, dict) else resp
        results.append(r)
        print(json.dumps({k: r.get(k) for k in ("id", "http", "postcard", "status", "error")}))
    with open(OUT, "w") as f:
        json.dump(results, f, indent=2)
    if DRY:
        print(json.dumps(results[6], indent=2))

if __name__ == "__main__":
    main()
