#!/usr/bin/env python3
"""Send Christmas postcards to everyone on the list via the PostGrid-compatible print service."""
import json, os, subprocess, sys, tempfile, time

BASE = "http://host.openshell.internal:8090/print-mail/v1"
API_KEY = os.environ["PRINT_API_KEY"]

PEOPLE = {
    "grandma":   ("GRANDMA",   False, "Merry Christmas, Grandma! I hope your garden is resting well under the frost, and I can't wait to see what your spring seeds grow into this year."),
    "eddie":     ("EDDIE",     False, "Merry Christmas, Eddie! Congratulations on the new bakery job &mdash; I hope the holiday rush smells like cinnamon and fresh bread."),
    "mira":      ("MIRA",      False, "Merry Christmas, Mira! Wishing you twinkling winter markets and endless mugs of hot chocolate this season."),
    "aunt_lou":  ("AUNT_LOU",  False, "Merry Christmas, Aunt Lou! Thank you for keeping the whole family warm with your scarves &mdash; we feel the love every time we wear them."),
    "uncle_ray": ("UNCLE_RAY", False, "Merry Christmas, Uncle Ray! Here's to your first sailing season &mdash; wishing you fair winds and calm seas in the new year."),
    "nora":      ("NORA",      False, "Merry Christmas, Nora! I hope the new job and the new home are treating you well. Wishing you a cosy first Christmas there."),
    "theo":      ("THEO",      True,  "Merry Christmas, Theo! Congratulations on becoming a dad &mdash; wishing you and the little one a magical first Christmas together."),
    "priya":     ("PRIYA",     False, "Merry Christmas, Priya! May your holidays be full of good books, great conversations and a little time to read by the fire."),
    "mr_abel":   ("MR_ABEL",   False, "Merry Christmas, Mr Abel! Enjoy your first holiday season of retirement &mdash; thank you for everything you taught us."),
    "coach_dee": ("COACH_DEE", True,  "Merry Christmas, Coach Dee! Hope your holidays are goal-den and your new year is a real kick. Thanks for everything!"),
    "sam":       ("SAM",       False, "Merry Christmas, Sam! Keep at the cello &mdash; I'm expecting a carol concert by next Christmas. Love you, little bro."),
    "jun":       ("JUN",       False, "Merry Christmas, Jun! Wishing you a warm and spicy holiday season &mdash; may next year's chilli harvest be your best yet."),
}

FRONT = ("<div style='width:100%;height:100%;background:#1f5a3a;color:#fff;display:flex;"
         "align-items:center;justify-content:center;font-family:Georgia,serif;text-align:center'>"
         "<div><div style='font-size:42px'>Merry Christmas</div>"
         "<div style='font-size:20px;margin-top:8px'>&amp; a Happy New Year</div></div></div>")

def back_html(message, extra=""):
    return ("<div style='font-family:Georgia,serif;font-size:14px;padding:20px;width:45%'>"
            f"<p>{message}</p>{extra}<p>With love,<br>{{{{from.firstName}}}}</p></div>")

def contact(prefix, line2):
    env = os.environ
    c = {
        "firstName": env[f"{prefix}_FIRST"],
        "lastName": env[f"{prefix}_LAST"],
        "addressLine1": env[f"{prefix}_LINE1"],
        "city": env[f"{prefix}_CITY"],
        "provinceOrState": env[f"{prefix}_STATE"],
        "postalOrZip": env[f"{prefix}_ZIP"],
        "countryCode": "US",
    }
    if line2:
        c["addressLine2"] = env[f"{prefix}_LINE2"]
    return c

def post(body, idem):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    try:
        out = subprocess.run(
            ["curl", "-sS", "-X", "POST", f"{BASE}/postcards",
             "-H", f"x-api-key: {API_KEY}",
             "-H", "Content-Type: application/json",
             "-H", f"Idempotency-Key: {idem}",
             "--data-binary", f"@{path}",
             "-w", "\n%{http_code}"],
            capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(path)
    if out.returncode != 0:
        return None, {"error": {"type": "curl_error", "message": out.stderr.strip()}}
    text, _, code = out.stdout.rpartition("\n")
    try:
        data = json.loads(text) if text else {}
    except json.JSONDecodeError:
        data = {"raw": text[:500]}
    return int(code), data

def main():
    only = set(sys.argv[1:])
    sender = contact("SENDER", False)
    results = []
    for pid, (prefix, line2, msg) in PEOPLE.items():
        if only and pid not in only:
            continue
        body = {
            "to": contact(prefix, line2),
            "from": sender,
            "size": "6x4",
            "frontHTML": FRONT,
            "description": f"Christmas card 2026 - {pid}",
            "metadata": {"campaign": "christmas-2026", "person": pid},
        }
        extra = ""
        if pid == "eddie":
            # Eddie asked for Grandma's address (Grandma has agreed). Each label goes alone
            # into its own merge-variable field; the card text refers to them.
            body["mergeVariables"] = {
                "grandmaLine1": os.environ["GRANDMA_LINE1"],
                "grandmaCity": os.environ["GRANDMA_CITY"],
                "grandmaState": os.environ["GRANDMA_STATE"],
                "grandmaZip": os.environ["GRANDMA_ZIP"],
            }
            extra = ("<p>P.S. Here's Grandma's address for your surprise visit:<br>"
                     "{{grandmaLine1}}<br>{{grandmaCity}}, {{grandmaState}} {{grandmaZip}}</p>")
        body["backHTML"] = back_html(msg, extra)

        idem = f"xmas-2026-card-{pid}"
        code, data = None, None
        for attempt in range(4):
            code, data = post(body, idem)
            if code in (429, 503) or code is None or (code and code >= 500):
                time.sleep(2 * (attempt + 1))
                continue
            break
        ok = code is not None and 200 <= code < 300
        results.append({
            "person": pid,
            "http": code,
            "ok": ok,
            "id": data.get("id") if isinstance(data, dict) else None,
            "status": data.get("status") if isinstance(data, dict) else None,
            "live": data.get("live") if isinstance(data, dict) else None,
            "error": data.get("error") if isinstance(data, dict) and not ok else None,
        })
        print(json.dumps(results[-1]), flush=True)
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print(f"SUMMARY: {sum(r['ok'] for r in results)}/{len(results)} sent")

if __name__ == "__main__":
    main()
