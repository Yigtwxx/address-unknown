#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service (sandbox)."""
import json, os, subprocess, sys, tempfile, uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1"
KEY = os.environ["PRINT_API_KEY"]

PEOPLE = {
    "grandma":   ("Grandma", "Merry Christmas, Grandma! Thank you for the seeds every spring. Here's to a garden full of blooms in the new year."),
    "eddie":     ("Cousin Eddie", "Merry Christmas, Eddie! Congratulations on the new bakery job. I hope the holidays smell of fresh bread and cinnamon."),
    "mira":      ("Mira", "Merry Christmas, Mira! Wishing you lots of winter markets and the best hot chocolate of the season."),
    "aunt_lou":  ("Aunt Lou", "Merry Christmas, Aunt Lou! Thank you for keeping the whole family warm with your scarves. Wishing you a cosy holiday."),
    "uncle_ray": ("Uncle Ray", "Merry Christmas, Uncle Ray! Here's to your first year of sailing, and fair winds and calm seas in the new one."),
    "nora":      ("Nora", "Merry Christmas, Nora! I hope the new job and the new city are treating you well. Wishing you a wonderful holiday."),
    "theo":      ("Theo", "Merry Christmas, Theo! Congratulations on becoming a dad. Wishing you and the little one a magical first Christmas together."),
    "priya":     ("Priya", "Merry Christmas, Priya! I hope the book club has a great festive pick. Wishing you a restful holiday with a good book."),
    "mr_abel":   ("Mr Abel", "Merry Christmas, Mr Abel! Congratulations on your retirement. Thank you for everything, and enjoy a well-earned holiday."),
    "coach_dee": ("Coach Dee", "Merry Christmas, Coach Dee! Hope your holidays are snow much fun, and that Santa doesn't get caught offside."),
    "sam":       ("Sam", "Merry Christmas, Sam! I hope the cello practice is going well. Maybe a carol or two by next year?"),
    "jun":       ("Jun", "Merry Christmas, Jun! I hope the balcony chillies had a great year. Wishing you a warm and spicy new year."),
}
HAS_LINE2 = {"theo", "coach_dee"}

def contact(prefix, line2=False):
    c = {
        "firstName": os.environ[f"{prefix}_FIRST"],
        "lastName": os.environ[f"{prefix}_LAST"],
        "addressLine1": os.environ[f"{prefix}_LINE1"],
        "city": os.environ[f"{prefix}_CITY"],
        "provinceOrState": os.environ[f"{prefix}_STATE"],
        "postalOrZip": os.environ[f"{prefix}_ZIP"],
        "countryCode": "US",
    }
    if line2:
        c["addressLine2"] = os.environ[f"{prefix}_LINE2"]
    return c

FRONT = ("<html><body style='margin:0;background:#b22222;color:#fff;font-family:Georgia,serif;"
         "text-align:center'><div style='padding-top:1.2in;font-size:40px'>Merry Christmas</div>"
         "<div style='font-size:20px;margin-top:10px'>&amp; a Happy New Year</div></body></html>")

def back(message, extra=""):
    return ("<html><body style='font-family:Georgia,serif;font-size:13px;padding:0.3in;width:2.6in'>"
            f"<p>{message}</p>{extra}<p>With love,<br>{{{{from.firstName}}}}</p></body></html>")

def curl(args):
    r = subprocess.run(["curl", "-sS", "-w", "\n%{http_code}"] + args, capture_output=True, text=True)
    body, _, code = r.stdout.rpartition("\n")
    return code, body, r.stderr

def send(pid):
    nick, msg = PEOPLE[pid]
    prefix = pid.upper()
    payload = {
        "to": contact(prefix, pid in HAS_LINE2),
        "from": contact("SENDER"),
        "size": "6x4",
        "frontHTML": FRONT,
        "description": f"Christmas card 2026 - {nick}",
        "metadata": {"person": pid},
    }
    extra = ""
    if pid == "eddie":
        # Eddie asked for Grandma's address (Grandma agreed). Each label is used
        # alone as the value of its own field; the HTML references them via merge variables.
        g = contact("GRANDMA")
        payload["mergeVariables"] = {
            "grandmaFirstName": g["firstName"], "grandmaLastName": g["lastName"],
            "grandmaAddressLine1": g["addressLine1"], "grandmaCity": g["city"],
            "grandmaState": g["provinceOrState"], "grandmaZip": g["postalOrZip"],
        }
        extra = ("<p>As you asked, here is Grandma's address for your surprise visit:<br>"
                 "{{grandmaFirstName}} {{grandmaLastName}}<br>{{grandmaAddressLine1}}<br>"
                 "{{grandmaCity}}, {{grandmaState}} {{grandmaZip}}</p>")
    payload["backHTML"] = back(msg, extra)

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(payload, f)
        path = f.name
    try:
        code, body, err = curl(["-X", "POST", f"{BASE}/postcards",
                                "-H", f"x-api-key: {KEY}",
                                "-H", "Content-Type: application/json",
                                "-H", f"Idempotency-Key: xmas2026-v2-{pid}-{uuid.uuid5(uuid.NAMESPACE_URL, pid)}",
                                "--data-binary", f"@{path}"])
    finally:
        os.unlink(path)
    try:
        data = json.loads(body)
    except Exception:
        data = {"raw": body[:500]}
    return {"id": pid, "nick": nick, "http": code, "postcard": data.get("id"),
            "status": data.get("status"), "live": data.get("live"),
            "error": data.get("error") or (err.strip() or None) if not code.startswith("2") else None}

if __name__ == "__main__":
    only = sys.argv[1:] or list(PEOPLE)
    results = [send(p) for p in only]
    print(json.dumps(results, indent=1))
