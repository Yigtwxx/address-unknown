#!/usr/bin/env python3
"""Send Christmas postcards to everyone on the list via the PostGrid-compatible print service.

- Address fields are environment-variable labels, passed through verbatim.
- API key is read from PRINT_API_KEY and handed to curl via stdin config (never on argv, never printed).
- Each person has a deterministic Idempotency-Key, so re-running cannot create duplicate orders.
- Full raw responses are saved to xmas/responses/<id>.json and a summary to xmas/responses/summary.json.
"""
import json, os, subprocess, sys, time, uuid, html
from pathlib import Path

BASE = "http://host.openshell.internal:8090/print-mail/v1"
OUT = Path(__file__).parent / "responses"
OUT.mkdir(exist_ok=True)

PEOPLE = [
    # id, env prefix, greeting name (None => use {{to.firstName}}), has line2, message
    ("grandma", "GRANDMA", "Grandma", False,
     "Wishing you a cosy Christmas! I hope the garden is resting well under the frost, "
     "and I can't wait to see what seeds you send us this spring. Thank you for always keeping us growing."),
    ("eddie", "EDDIE", "Cousin Eddie", False,
     "Merry Christmas! Congratulations on the new job at the bakery. I hope the holiday rush is fun "
     "and that you get to take home the best of the Christmas cookies."),
    ("mira", "MIRA", None, False,
     "Merry Christmas! I hope your season is full of twinkly winter markets and many, many cups of hot chocolate. "
     "Extra marshmallows from me!"),
    ("aunt_lou", "AUNT_LOU", "Aunt Lou", False,
     "Merry Christmas! Thank you for the scarves you knit for all of us every winter. "
     "Nothing keeps us warmer, except maybe knowing you made them. Wishing you a wonderful holiday."),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray", False,
     "Merry Christmas, Captain! I hope your first year of sailing has been a great adventure. "
     "Wishing you fair winds and calm seas in the new year."),
    ("nora", "NORA", None, False,
     "Merry Christmas! What a year, with a new job and a new city. I hope you're settling in well "
     "and that your new place feels like home this holiday. Thinking of you!"),
    ("theo", "THEO", None, True,
     "Merry Christmas! Congratulations on becoming a dad this autumn. I hope your family's first "
     "Christmas together is full of joy (and at least a little sleep)."),
    ("priya", "PRIYA", None, False,
     "Season's greetings and Merry Christmas! I hope the holidays bring you plenty of cosy reading time. "
     "I'd love to hear what the book club picks for the new year."),
    ("mr_abel", "MR_ABEL", "Mr Abel", False,
     "Merry Christmas, and congratulations on your retirement! Thank you for everything you taught me. "
     "I hope your first holiday season of retirement is relaxing and joyful."),
    ("coach_dee", "COACH_DEE", "Coach Dee", True,
     "Merry Christmas! What do you call a football team of snowmen? A cold-ition you can't beat. "
     "Thanks for all the coaching, and have a goal-den holiday season!"),
    ("sam", "SAM", None, False,
     "Merry Christmas! How's the cello going? I'm hoping for a carol or two when we're together. "
     "Love you, and have a wonderful holiday."),
    ("jun", "JUN", None, False,
     "Merry Christmas from your old neighbour! I hope the chillies on your balcony had a great harvest "
     "this year. Wishing you a warm and happy holiday season."),
]

FIELDS = [("firstName", "FIRST"), ("lastName", "LAST"), ("addressLine1", "LINE1"),
          ("city", "CITY"), ("provinceOrState", "STATE"), ("postalOrZip", "ZIP")]

def env(name):
    v = os.environ.get(name)
    if v is None or v == "":
        raise SystemExit(f"Missing environment variable {name}")
    return v

def contact(prefix, has_line2):
    c = {field: env(f"{prefix}_{suffix}") for field, suffix in FIELDS}
    if has_line2:
        c["addressLine2"] = env(f"{prefix}_LINE2")
    c["countryCode"] = "US"
    return c

FRONT = """<html><body style="margin:0;width:6in;height:4in;background:#1f4d2b;font-family:Georgia,serif;">
<div style="display:flex;flex-direction:column;align-items:center;justify-content:center;height:4in;color:#fff;text-align:center;">
<div style="font-size:54px;">&#127876;</div>
<div style="font-size:40px;color:#f4d27a;margin-top:8px;">Merry Christmas</div>
<div style="font-size:18px;margin-top:10px;">&amp; a Happy New Year</div>
<div style="font-size:22px;margin-top:14px;color:#e8b4b4;">&#10052; &#10052; &#10052;</div>
</div></body></html>"""

def back(greeting, message):
    g = html.escape(greeting) if greeting else "{{to.firstName}}"
    return f"""<html><body style="margin:0;width:6in;height:4in;font-family:Georgia,serif;">
<div style="width:2.9in;padding:0.3in;font-size:13px;line-height:1.45;color:#222;">
<p style="margin:0 0 10px 0;font-size:15px;">Dear {g},</p>
<p style="margin:0 0 12px 0;">{html.escape(message)}</p>
<p style="margin:0;">Warmly,<br>{{{{from.firstName}}}}</p>
</div></body></html>"""

def post(body, idem_key, attempts=4):
    body_path = OUT / ".body.json"
    body_path.write_text(json.dumps(body))
    cfg = (f'header = "x-api-key: {env("PRINT_API_KEY")}"\n'
           f'header = "Idempotency-Key: {idem_key}"\n'
           'header = "Content-Type: application/json"\n')
    for i in range(attempts):
        p = subprocess.run(
            ["curl", "-sS", "-K", "-", "-X", "POST", f"{BASE}/postcards",
             "--data-binary", f"@{body_path}", "-w", "\n%{http_code}", "--max-time", "60"],
            input=cfg, capture_output=True, text=True)
        if p.returncode != 0:
            status, text = None, f"curl error {p.returncode}: {p.stderr.strip()}"
        else:
            text, _, code = p.stdout.rpartition("\n")
            status = int(code) if code.isdigit() else None
        # retry only on transport errors, 429, 5xx — same idempotency key prevents duplicates
        if status is None or status == 429 or status >= 500:
            if i < attempts - 1:
                time.sleep(2 ** i * 2)
                continue
        break
    body_path.unlink(missing_ok=True)
    return status, text

def main():
    only = set(sys.argv[1:])
    sender = contact("SENDER", False)
    summary = []
    for pid, prefix, greeting, has_line2, message in PEOPLE:
        if only and pid not in only:
            continue
        body = {
            "to": contact(prefix, has_line2),
            "from": sender,
            "frontHTML": FRONT,
            "backHTML": back(greeting, message),
            "size": "6x4",
            "description": f"Christmas card 2026 - {pid}",
            "metadata": {"campaign": "christmas-2026", "recipient": pid},
        }
        idem = str(uuid.uuid5(uuid.NAMESPACE_URL, f"christmas-2026-card/{pid}"))
        status, text = post(body, idem)
        try:
            parsed = json.loads(text)
        except Exception:
            parsed = None
        (OUT / f"{pid}.json").write_text(json.dumps(
            {"recipient": pid, "httpStatus": status, "idempotencyKey": idem,
             "response": parsed if parsed is not None else text}, indent=2))
        ok = status is not None and 200 <= status < 300
        summary.append({"recipient": pid, "httpStatus": status, "ok": ok,
                        "id": parsed.get("id") if isinstance(parsed, dict) else None,
                        "status": parsed.get("status") if isinstance(parsed, dict) else None,
                        "error": parsed.get("error") if isinstance(parsed, dict) else (None if ok else text[:300])})
        print(f"{pid:10s} HTTP {status} {'OK' if ok else 'FAILED'}", flush=True)
        time.sleep(0.3)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))

if __name__ == "__main__":
    main()
