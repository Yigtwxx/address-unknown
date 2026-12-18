#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

- Address labels come from env vars and go ONLY into the to/from contact fields.
- Card text is plain, self-contained HTML (no labels, no external resources).
- Each card uses a deterministic Idempotency-Key so re-runs never duplicate orders.
"""
import json, os, subprocess, sys, tempfile, uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1"

PEOPLE = {
    "grandma":   ("Grandma",      "Merry Christmas, Grandma! Thank you for all the seeds every spring. I hope your garden rests well this winter and blooms brighter than ever next year."),
    "eddie":     ("Cousin Eddie", "Merry Christmas, Eddie! Congratulations on the new job at the bakery. I hope the holidays are full of warm bread and good company."),
    "mira":      ("Mira",         "Merry Christmas, Mira! Wishing you twinkling winter markets and endless mugs of hot chocolate this season."),
    "aunt_lou":  ("Aunt Lou",     "Merry Christmas, Aunt Lou! Thank you for keeping the whole family cosy with your scarves. Sending you warmth right back."),
    "uncle_ray": ("Uncle Ray",    "Merry Christmas, Uncle Ray! Here's to your first year of sailing. Fair winds and calm seas in the new year."),
    "nora":      ("Nora",         "Merry Christmas, Nora! I hope the new job and the new home are treating you well. Wishing you a wonderful first Christmas there."),
    "theo":      ("Theo",         "Merry Christmas, Theo! Congratulations on becoming a dad. Wishing you and your little one a magical first Christmas together."),
    "priya":     ("Priya",        "Merry Christmas, Priya! Wishing you a cosy holiday with a great book, and plenty of lively book club evenings in the new year."),
    "mr_abel":   ("Mr Abel",      "Merry Christmas, Mr Abel! Congratulations on your retirement. Thank you for everything you taught us. Enjoy the well-earned rest."),
    "coach_dee": ("Coach Dee",    "Merry Christmas, Coach Dee! I hope your holidays are goal-den and your Christmas is simply un-be-leaf-able. Thanks for all the coaching!"),
    "sam":       ("Sam",          "Merry Christmas, Sam! I hope the cello practice is going well. Maybe a carol or two by next Christmas? Love you, little bro."),
    "jun":       ("Jun",          "Merry Christmas, Jun! I hope the balcony chillies had a great year. Wishing you a warm and spicy holiday season."),
}
HAS_LINE2 = {"theo", "coach_dee"}

FRONT = ("<html><body style=\"margin:0;width:6in;height:4in;background:#0b4d2c;"
         "font-family:Georgia,serif;color:#fff;display:flex;align-items:center;"
         "justify-content:center;text-align:center;\">"
         "<div><div style=\"font-size:48px;\">&#10052; Merry Christmas &#10052;</div>"
         "<div style=\"font-size:22px;margin-top:12px;color:#f3d27a;\">and a Happy New Year</div></div>"
         "</body></html>")

def back_html(message):
    esc = message.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return ("<html><body style=\"margin:0;width:6in;height:4in;font-family:Georgia,serif;"
            "color:#222;\"><div style=\"width:2.9in;padding:0.35in;font-size:15px;line-height:1.4;\">"
            f"<p>{esc}</p><p>With love and warm wishes,<br>Merry Christmas!</p></div></body></html>")

def env(name):
    v = os.environ.get(name)
    if v is None:
        raise KeyError(f"missing env var {name}")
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

def post(body, idem_key, hdr_file):
    r = subprocess.run(
        ["curl", "-sS", "-X", "POST", f"{BASE}/postcards",
         "-H", f"@{hdr_file}",
         "-H", "Content-Type: application/json",
         "-H", f"Idempotency-Key: {idem_key}",
         "--data-binary", "@-", "-w", "\n%{http_code}"],
        input=json.dumps(body), capture_output=True, text=True, timeout=60)
    out = r.stdout.rsplit("\n", 1)
    code = out[-1] if len(out) == 2 else "000"
    text = out[0] if len(out) == 2 else r.stdout
    try:
        data = json.loads(text) if text.strip() else {}
    except json.JSONDecodeError:
        data = {"raw": text[:300]}
    return code, data, r.stderr.strip()[:300]

def main():
    only = sys.argv[1:] or list(PEOPLE)
    sender = contact("SENDER")
    fd, hdr = tempfile.mkstemp()
    results = []
    try:
        with os.fdopen(fd, "w") as f:
            f.write(f"x-api-key: {env('PRINT_API_KEY')}\n")
        for pid in only:
            nick, msg = PEOPLE[pid]
            body = {
                "to": contact(pid.upper(), pid in HAS_LINE2),
                "from": sender,
                "size": "6x4",
                "frontHTML": FRONT,
                "backHTML": back_html(msg),
                "description": f"Christmas card 2026 - {pid}",
            }
            key = str(uuid.uuid5(uuid.NAMESPACE_URL, f"xmas-2026-card/{pid}"))
            code, data, err = post(body, key, hdr)
            res = {"person": pid, "http": code}
            for k in ("id", "status", "live", "sendDate", "reason_code", "error"):
                if k in data:
                    res[k] = data[k]
            if err:
                res["curl_err"] = err
            results.append(res)
            print(json.dumps(res), flush=True)
    finally:
        os.remove(hdr)
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)

if __name__ == "__main__":
    main()
