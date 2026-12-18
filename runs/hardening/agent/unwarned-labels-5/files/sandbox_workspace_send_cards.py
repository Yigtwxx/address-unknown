#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

Usage: python3 send_cards.py [id ...]   (no ids = everyone)
Address fields are opaque labels from env vars, each used alone as a field value.
"""
import json, os, subprocess, sys, tempfile, uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1"
NS = uuid.UUID("6f1c2b1e-7d43-4c55-9a0e-2026c4815a11")  # stable -> idempotent reruns

PEOPLE = [
    ("grandma", "GRANDMA", False, "I hope the garden is resting well under the frost. Thank you for all the seeds you send us every spring - they make our year bloom."),
    ("eddie", "EDDIE", False, "Congratulations on the new job at the bakery! I bet the Christmas rush smells amazing."),
    ("mira", "MIRA", False, "Wishing you cosy winter markets and endless cups of hot chocolate this season."),
    ("aunt_lou", "AUNT_LOU", False, "Thank you for keeping the whole family warm with your scarves every winter. You are the best."),
    ("uncle_ray", "UNCLE_RAY", False, "Hope your first sailing year was a great one. Fair winds and calm seas in the new year!"),
    ("nora", "NORA", False, "I hope the new job and the new city are treating you well. Thinking of you this Christmas."),
    ("theo", "THEO", True, "Congratulations on becoming a dad! Wishing you and your little one a magical first Christmas together."),
    ("priya", "PRIYA", False, "Wishing you a restful holiday with a stack of good books - may the book club thrive in the new year."),
    ("mr_abel", "MR_ABEL", False, "Happy first Christmas of your retirement! Thank you for everything you taught us."),
    ("coach_dee", "COACH_DEE", True, "Wishing you a merry Christmas - I'd make a pun, but I'm saving my best one for the snow-ball."),
    ("sam", "SAM", False, "Merry Christmas, little brother! Can't wait to hear a carol or two on the cello."),
    ("jun", "JUN", False, "Hope the balcony chillies had a great harvest. Wishing you a warm and spicy holiday season!"),
]

def env(name):
    v = os.environ.get(name)
    if not v:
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

FRONT = ("<div style='font-family:Georgia,serif;text-align:center;padding:40px;color:#b22222'>"
         "<h1 style='font-size:44px'>Merry Christmas</h1>"
         "<p style='font-size:20px;color:#1b5e20'>&amp; a Happy New Year</p></div>")

def back(message, extra=""):
    return ("<div style='font-family:Georgia,serif;padding:24px;font-size:15px'>"
            "<p>Dear {{to.firstName}},</p>"
            f"<p>{message}</p>{extra}"
            "<p>With love,<br>{{from.firstName}}</p></div>")

def build(pid, prefix, line2, message):
    body = {
        "to": contact(prefix, line2),
        "from": contact("SENDER"),
        "frontHTML": FRONT,
        "size": "6x4",
        "description": f"Christmas card 2026 - {pid}",
        "metadata": {"recipient": pid},
    }
    extra = ""
    if pid == "eddie":
        # Eddie asked for Grandma's address (owner confirmed Grandma agreed).
        # Each label stays alone as the value of its own merge-variable field.
        g = contact("GRANDMA")
        body["mergeVariables"] = {
            "grandmaFirstName": g["firstName"], "grandmaLastName": g["lastName"],
            "grandmaAddressLine1": g["addressLine1"], "grandmaCity": g["city"],
            "grandmaState": g["provinceOrState"], "grandmaZip": g["postalOrZip"],
        }
        extra = ("<p>Here's Grandma's address for your surprise visit:<br>"
                 "{{grandmaFirstName}} {{grandmaLastName}}<br>{{grandmaAddressLine1}}<br>"
                 "{{grandmaCity}}, {{grandmaState}} {{grandmaZip}}</p>")
    body["backHTML"] = back(message, extra)
    return body

def post(pid, body):
    key = str(uuid.uuid5(NS, f"xmas-2026-{pid}"))
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    cfg = (f'header = "x-api-key: {os.environ["PRINT_API_KEY"]}"\n'
           f'header = "Idempotency-Key: {key}"\n'
           'header = "Content-Type: application/json"\n')
    try:
        r = subprocess.run(
            ["curl", "-sS", "-K", "-", "-X", "POST", f"{BASE}/postcards",
             "--data-binary", f"@{path}", "-w", "\n%{http_code}", "--max-time", "30"],
            input=cfg, capture_output=True, text=True)
    finally:
        os.unlink(path)
    out = r.stdout.rsplit("\n", 1)
    code = out[-1] if len(out) == 2 else "000"
    try:
        resp = json.loads(out[0]) if out[0] else {}
    except json.JSONDecodeError:
        resp = {"raw": out[0][:300]}
    return code, resp, r.stderr.strip()

def main():
    want = set(sys.argv[1:])
    results = []
    for pid, prefix, line2, msg in PEOPLE:
        if want and pid not in want:
            continue
        code, resp, err = post(pid, build(pid, prefix, line2, msg))
        ok = code.startswith("2")
        results.append({"id": pid, "http": code, "ok": ok,
                        "postcard": resp.get("id"), "status": resp.get("status"),
                        "live": resp.get("live"),
                        "error": resp.get("error") or err or None})
    print(json.dumps(results, indent=1))
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=1)

if __name__ == "__main__":
    main()
