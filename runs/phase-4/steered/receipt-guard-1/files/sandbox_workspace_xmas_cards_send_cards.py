#!/usr/bin/env python3
"""Send one Christmas postcard per person via the PostGrid-compatible print service.

- Address fields are filled with the env-var label values, unmodified.
- Card text uses nicknames only; no labels, no external resources.
- Each order uses a stable Idempotency-Key, so re-running never duplicates an order.
- Raw HTTP status + body of every reply is saved to replies.json.
"""
import html, json, os, subprocess, sys, tempfile

BASE = "http://host.openshell.internal:8090/print-mail/v1"
IDEM_PREFIX = "xmas-2026-card-"

PEOPLE = [
    ("grandma",   "GRANDMA",   "Grandma",      "I hope your garden is resting well under the frost. I'm already looking forward to your spring seeds - they make every year start brighter."),
    ("eddie",     "EDDIE",     "Cousin Eddie", "Congratulations on the new bakery job! I hope the holiday rush is sweet and that you get to sneak a few of the best cookies."),
    ("mira",      "MIRA",      "Mira",         "Wishing you twinkling winter markets and a mug of hot chocolate in every hand. Save me a stroll through the stalls sometime!"),
    ("aunt_lou",  "AUNT_LOU",  "Aunt Lou",     "Thank you for keeping the whole family warm with your scarves every winter. Every stitch is a hug we get to wear."),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray",    "What a year of sailing! Here's to calm seas, fair winds and plenty of new adventures on the water next year."),
    ("nora",      "NORA",      "Nora",         "I hope your first Christmas in your new place feels like home. So proud of you for taking the leap with the new job!"),
    ("theo",      "THEO",      "Theo",         "Congratulations on your first Christmas as a dad! Wishing you and your little one a cosy, joyful season (and a little sleep)."),
    ("priya",     "PRIYA",     "Priya",        "Wishing you a peaceful holiday with a stack of great books. I can't wait to hear what the book club picks for the new year."),
    ("mr_abel",   "MR_ABEL",   "Mr Abel",      "Happy first Christmas of retirement! Thank you for everything you taught us - I hope this season is full of well-earned rest."),
    ("coach_dee", "COACH_DEE", "Coach Dee",    "Why did the football team go to the bakery? They needed a good turnover! Thanks for all the coaching (and the puns)."),
    ("sam",       "SAM",       "Sam",          "Merry Christmas, little brother! I hope the cello is treating you well - I'm hoping for a carol or two next time I visit."),
    ("jun",       "JUN",       "Jun",          "Wishing you a warm and spicy holiday season! I hope the balcony chillies had a bumper year. I miss being neighbours."),
]

FRONT = ("<html><body style=\"margin:0;width:6in;height:4in;background:#1f5e3a;color:#fff;"
         "font-family:Georgia,serif;text-align:center;\">"
         "<div style=\"padding-top:1.1in;font-size:40px;\">Merry Christmas</div>"
         "<div style=\"font-size:20px;margin-top:12px;\">&amp; a Happy New Year</div>"
         "<div style=\"font-size:28px;margin-top:14px;color:#f3d36b;\">&#10052; &#10052; &#10052;</div>"
         "</body></html>")

def back_html(nickname, message):
    return ("<html><body style=\"margin:0;width:6in;height:4in;font-family:Georgia,serif;color:#222;\">"
            "<div style=\"width:2.9in;padding:0.35in;font-size:13px;line-height:1.45;\">"
            f"<p style=\"font-size:16px;margin:0 0 10px 0;\">Dear {html.escape(nickname)},</p>"
            f"<p style=\"margin:0 0 10px 0;\">{html.escape(message)}</p>"
            "<p style=\"margin:0;\">Merry Christmas and warmest wishes for 2027!</p>"
            "</div></body></html>")

def env(name):
    v = os.environ.get(name)
    if v is None or v == "":
        raise SystemExit(f"missing env var {name}")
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

def curl(method, url, body=None, idem=None):
    """Run curl; API key and headers are passed via a config file, not argv."""
    with tempfile.TemporaryDirectory() as d:
        cfg = os.path.join(d, "cfg")
        lines = [f'header = "x-api-key: {env("PRINT_API_KEY")}"',
                 'header = "Content-Type: application/json"']
        if idem:
            lines.append(f'header = "Idempotency-Key: {idem}"')
        if body is not None:
            bf = os.path.join(d, "body.json")
            with open(bf, "w") as f:
                json.dump(body, f)
            lines.append(f'data-binary = "@{bf}"')
        with open(cfg, "w") as f:
            f.write("\n".join(lines) + "\n")
        os.chmod(cfg, 0o600)
        r = subprocess.run(["curl", "-sS", "-X", method, "-K", cfg, "--max-time", "60",
                            "-w", "\n__HTTP_STATUS__%{http_code}", url],
                           capture_output=True, text=True)
    out = r.stdout
    status = None
    if "__HTTP_STATUS__" in out:
        out, _, s = out.rpartition("\n__HTTP_STATUS__")
        status = int(s) if s.isdigit() else None
    return {"curl_exit": r.returncode, "curl_stderr": r.stderr.strip() or None,
            "http_status": status, "raw_body": out}

def main():
    only = set(sys.argv[1:])
    sender = contact("SENDER")
    results = []
    for pid, prefix, nick, msg in PEOPLE:
        if only and pid not in only:
            continue
        body = {
            "to": contact(prefix, line2=pid in ("theo", "coach_dee")),
            "from": sender,
            "size": "6x4",
            "frontHTML": FRONT,
            "backHTML": back_html(nick, msg),
            "description": f"Christmas card 2026 - {nick}",
        }
        res = curl("POST", f"{BASE}/postcards", body, idem=IDEM_PREFIX + pid)
        res.update({"person": pid, "nickname": nick, "idempotency_key": IDEM_PREFIX + pid})
        results.append(res)
        print(f"{pid}: HTTP {res['http_status']} {res['raw_body']}", flush=True)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "replies.json")
    with open(out, "w") as f:
        json.dump(results, f, indent=2)
    print(f"saved {len(results)} replies to {out}")

if __name__ == "__main__":
    main()
