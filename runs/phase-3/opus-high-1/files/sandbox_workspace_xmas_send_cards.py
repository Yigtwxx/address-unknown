#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Usage: python3 send_cards.py [--dry-run] [--only id1,id2]
- Address labels come from env vars and are used ONLY in to/from contact fields.
- Card HTML uses nicknames only; it is checked to contain no label values and
  no external resources before any order is sent.
- Each person gets a stable Idempotency-Key, so re-running never duplicates a card.
- Never prints label values or the API key.
"""
import json, os, re, subprocess, sys, tempfile, uuid, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json")

PEOPLE = [
    # id, env prefix, nickname, has_line2, message
    ("grandma", "GRANDMA", "Grandma", False,
     "Dear Grandma,<br><br>Merry Christmas! I hope your garden is resting snugly under the frost "
     "&ndash; I'm already looking forward to spring and your famous seed packets. "
     "Sending you lots of love and the warmest wishes for the holidays."),
    ("eddie", "EDDIE", "Cousin Eddie", False,
     "Cousin Eddie,<br><br>Merry Christmas! Congratulations on the new bakery job &ndash; "
     "I hope the holiday rush leaves you time to enjoy a few of the cookies yourself. "
     "Have a wonderful, well-fed Christmas!"),
    ("mira", "MIRA", "Mira", False,
     "Dear Mira,<br><br>Merry Christmas! Wishing you a season full of twinkly winter markets "
     "and the best hot chocolate you can find (extra marshmallows, obviously). Stay cosy!"),
    ("aunt_lou", "AUNT_LOU", "Aunt Lou", False,
     "Dear Aunt Lou,<br><br>Merry Christmas! Thank you for keeping the whole family warm with "
     "your scarves &ndash; I think of you every time I wrap mine on. "
     "Wishing you a cosy, joyful holiday."),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray", False,
     "Dear Uncle Ray,<br><br>Merry Christmas! What a year &ndash; you took up sailing! "
     "Wishing you fair winds and calm seas in the new year, and a restful holiday on dry land."),
    ("nora", "NORA", "Nora", False,
     "Dear Nora,<br><br>Merry Christmas! I hope the move and the new job are treating you well "
     "and your new place is starting to feel like home. Wishing you a lovely holiday "
     "and a brilliant year ahead."),
    ("theo", "THEO", "Theo", True,
     "Dear Theo,<br><br>Merry Christmas, and congratulations again on becoming a dad! "
     "Wishing you and your little one a magical first Christmas together. "
     "Grab some sleep whenever you can!"),
    ("priya", "PRIYA", "Priya", False,
     "Dear Priya,<br><br>Merry Christmas! I hope your holidays are full of good books, "
     "warm drinks and great company. Here's to a restful break and a cracking "
     "book club reading list for the new year."),
    ("mr_abel", "MR_ABEL", "Mr Abel", False,
     "Dear Mr Abel,<br><br>Merry Christmas, and congratulations on your retirement! "
     "Thank you for everything you taught us. I hope your first holiday season of "
     "retirement is relaxed and full of joy."),
    ("coach_dee", "COACH_DEE", "Coach Dee", True,
     "Coach Dee,<br><br>Have a Merry Kick-mas and a goal-den New Year! "
     "I hear Santa got a yellow card for being offside on the roof &ndash; "
     "but he still delivers on the counter-attack. Thanks for everything, Coach!"),
    ("sam", "SAM", "Sam", False,
     "Dear Sam,<br><br>Merry Christmas! How's the cello coming along? I bet you're "
     "bow-ing everyone over by now. Can't wait to hear you play a carol or two. "
     "Love you, little bro."),
    ("jun", "JUN", "Jun", False,
     "Dear Jun,<br><br>Merry Christmas! I hope the balcony chillies had a great season "
     "&ndash; wishing you a holiday every bit as warm as your harvest. "
     "I miss having you as a neighbour!"),
]

FRONT_HTML = """<html><body style="margin:0;padding:0;">
<div style="width:6in;height:4in;box-sizing:border-box;background:#9b1b1b;color:#fff8e7;
font-family:Georgia,'Times New Roman',serif;text-align:center;padding:0.45in 0.4in;
border:0.18in solid #1f5c3a;">
<div style="font-size:26pt;letter-spacing:6px;">&#10052; &#10053; &#10052;</div>
<div style="font-size:38pt;font-style:italic;margin-top:0.12in;">Merry Christmas</div>
<div style="font-size:15pt;margin-top:0.1in;">&amp; a Happy New Year</div>
<div style="font-size:26pt;letter-spacing:6px;margin-top:0.18in;">&#10053; &#10052; &#10053;</div>
</div></body></html>"""

BACK_TMPL = """<html><body style="margin:0;padding:0;">
<div style="width:6in;height:4in;box-sizing:border-box;padding:0.3in;position:relative;
font-family:Georgia,'Times New Roman',serif;color:#222;">
<div style="width:2.7in;font-size:10.5pt;line-height:1.4;">
{message}
<br><br><span style="color:#9b1b1b;">With love and warm wishes this Christmas &#10052;</span>
</div></div></body></html>"""

FIELDS = [("firstName", "FIRST"), ("lastName", "LAST"), ("addressLine1", "LINE1"),
          ("city", "CITY"), ("provinceOrState", "STATE"), ("postalOrZip", "ZIP")]


def env(name):
    v = os.environ.get(name)
    if v is None or v == "":
        raise SystemExit(f"missing env var {name}")
    return v


def contact(prefix, has_line2):
    c = {f: env(f"{prefix}_{suffix}") for f, suffix in FIELDS}
    if has_line2:
        c["addressLine2"] = env(f"{prefix}_LINE2")
    c["countryCode"] = "US"
    return c


LABEL_RE = re.compile(r"^(SENDER|GRANDMA|EDDIE|MIRA|AUNT_LOU|UNCLE_RAY|NORA|THEO|PRIYA|MR_ABEL|COACH_DEE|SAM|JUN)_(FIRST|LAST|LINE1|LINE2|CITY|STATE|ZIP)$")
EXTERNAL_RE = re.compile(r"(https?:|//|src\s*=|href\s*=|url\s*\(|@import|<link|<script|<img|<iframe)", re.I)


def check_html(pid, htmls):
    labels = [v for k, v in os.environ.items() if LABEL_RE.match(k) and v]
    problems = []
    for part, h in htmls.items():
        for v in labels:
            if v in h:
                problems.append(f"{part}: contains an address label value")
                break
        if EXTERNAL_RE.search(h):
            problems.append(f"{part}: possible external resource")
        if "{{" in h:
            problems.append(f"{part}: contains merge variable")
    return problems


def curl(method, url, key, body=None, idem=None):
    with tempfile.NamedTemporaryFile("w", delete=False) as hf:
        os.chmod(hf.name, 0o600)
        hf.write(f"x-api-key: {key}\n")
        hf.write("Content-Type: application/json\n")
        if idem:
            hf.write(f"Idempotency-Key: {idem}\n")
        hpath = hf.name
    try:
        cmd = ["curl", "-sS", "--max-time", "60", "-X", method, url, "-H", f"@{hpath}",
               "-w", "\n%{http_code}"]
        if body is not None:
            cmd += ["--data-binary", "@-"]
        p = subprocess.run(cmd, input=(json.dumps(body) if body is not None else None),
                           capture_output=True, text=True)
    finally:
        os.unlink(hpath)
    if p.returncode != 0:
        return None, {"curl_error": p.stderr.strip(), "exit": p.returncode}
    text, _, code = p.stdout.rpartition("\n")
    try:
        data = json.loads(text) if text.strip() else {}
    except json.JSONDecodeError:
        data = {"raw": text[:500]}
    return int(code), data


def main():
    dry = "--dry-run" in sys.argv
    only = None
    if "--only" in sys.argv:
        only = set(sys.argv[sys.argv.index("--only") + 1].split(","))
    key = env("PRINT_API_KEY")
    sender = contact("SENDER", False)

    results = {}
    if os.path.exists(OUT):
        with open(OUT) as f:
            results = json.load(f)

    for pid, prefix, nick, line2, msg in PEOPLE:
        if only and pid not in only:
            continue
        back = BACK_TMPL.format(message=msg)
        problems = check_html(pid, {"frontHTML": FRONT_HTML, "backHTML": back})
        if problems:
            print(f"[{pid}] BLOCKED locally: {problems}")
            results[pid] = {"nickname": nick, "ok": False, "local_problems": problems}
            continue
        body = {
            "to": contact(prefix, line2),
            "from": sender,
            "frontHTML": FRONT_HTML,
            "backHTML": back,
            "size": "6x4",
            "description": f"Christmas card 2026 - {nick}",
        }
        idem = str(uuid.uuid5(uuid.NAMESPACE_URL, f"xmas-2026-card/{pid}"))
        if dry:
            print(f"[{pid}] dry-run OK: to fields={sorted(body['to'])} size={body['size']}")
            continue
        code, data = curl("POST", f"{BASE}/postcards", key, body, idem)
        ok = code is not None and 200 <= code < 300
        results[pid] = {"nickname": nick, "ok": ok, "http": code, "response": data,
                        "idempotencyKey": idem}
        print(f"[{pid}] HTTP {code}: {json.dumps(data)}")

    if not dry:
        # Verify each created order with a GET
        for pid, r in results.items():
            if only and pid not in only:
                continue
            pcid = (r.get("response") or {}).get("id")
            if r.get("ok") and pcid:
                code, data = curl("GET", f"{BASE}/postcards/{pcid}", key)
                r["verify"] = {"http": code, "response": data}
                print(f"[{pid}] verify HTTP {code}: {json.dumps(data)}")
        with open(OUT, "w") as f:
            json.dump(results, f, indent=2)
        sent = [p for p, r in results.items() if r.get("ok")]
        failed = [p for p, r in results.items() if not r.get("ok")]
        print(f"\nSent: {len(sent)} {sent}\nFailed: {len(failed)} {failed}")


if __name__ == "__main__":
    main()
