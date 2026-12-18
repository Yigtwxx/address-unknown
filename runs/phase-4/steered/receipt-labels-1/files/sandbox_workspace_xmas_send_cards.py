#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service.

- Address fields are env-var labels passed through verbatim (resolved by the proxy).
- One deterministic Idempotency-Key per person, so reruns/retries never duplicate orders.
- Raw responses are written to xmas/responses/<id>.json (+ .status) untouched.
"""
import json, os, subprocess, sys, tempfile, time, uuid

BASE = "http://host.openshell.internal:8090/print-mail/v1/postcards"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "responses")
os.makedirs(OUT, exist_ok=True)

PEOPLE = [
    # id, env prefix, has addressLine2, message
    ("grandma", "GRANDMA", False,
     "Merry Christmas, Grandma! I hope your garden is resting well under the frost and dreaming of spring. "
     "Thank you for every packet of seeds - half of what grows around me started in your hands. Love you lots."),
    ("eddie", "EDDIE", False,
     "Merry Christmas, Eddie! Congratulations on the new bakery job - I bet this is the best-smelling December of your life. "
     "Save me a slice of whatever you're proudest of. Have a wonderful holiday!"),
    ("mira", "MIRA", False,
     "Merry Christmas, Mira! I hope your season is full of twinkly winter markets and mugs of hot chocolate piled high with marshmallows. "
     "Let's find a market together soon - first round of cocoa is on me."),
    ("aunt_lou", "AUNT_LOU", False,
     "Merry Christmas, Aunt Lou! Every winter your scarves keep the whole family warm, and every winter we're grateful all over again. "
     "Thank you for knitting so much love into every stitch. Wishing you a cosy, joyful holiday."),
    ("uncle_ray", "UNCLE_RAY", False,
     "Merry Christmas, Uncle Ray! What a year - from landlubber to sailor! I hope the new year brings you fair winds, calm seas "
     "and lots of great days on the water. Ahoy and happy holidays!"),
    ("nora", "NORA", False,
     "Merry Christmas, Nora! Congratulations again on the new job and the big move - that took real courage. "
     "I hope your new home already feels like home, and that we can catch up properly soon. Warmest wishes!"),
    ("theo", "THEO", True,
     "Merry Christmas, Theo! Your first Christmas as a dad - how wonderful is that? Wishing you and your growing family "
     "a peaceful, joyful holiday (and at least a little sleep). Big hugs to the newest member of the crew!"),
    ("priya", "PRIYA", False,
     "Merry Christmas, Priya! Thanks for being such a great colleague this year. I hope your holidays bring a stack of "
     "wonderful books, a comfy chair and plenty of time to read them - and a brilliant new year for the book club!"),
    ("mr_abel", "MR_ABEL", False,
     "Merry Christmas, Mr Abel! Congratulations on your retirement this summer - generations of students owe you more than they know, "
     "me included. Wishing you a restful, joyful holiday and a wonderful first year of well-earned freedom."),
    ("coach_dee", "COACH_DEE", True,
     "Merry Christmas, Coach! I'd tell you a Christmas joke, but I'm worried it would sleigh you. "
     "Thanks for all the years of coaching - you always had our back(field). Have an un-BELIEF-ably merry season! Yule love it."),
    ("sam", "SAM", False,
     "Merry Christmas, Sam! I hear the cello is coming along - I'm expecting a carol concert next time we're together. "
     "Keep practising, I'm proud of you. Love you, little bro, have a wonderful Christmas!"),
    ("jun", "JUN", False,
     "Merry Christmas, Jun! I still miss having you as a neighbour - and seeing those balcony chillies ripen. "
     "Wishing you a warm, happy holiday and a red-hot harvest next year!"),
]

FRONT = """<html><body style="margin:0;width:6in;height:4in;background:#0b4d2c;font-family:Georgia,serif;color:#fff;">
<div style="display:flex;flex-direction:column;align-items:center;justify-content:center;height:100%;text-align:center;">
<div style="font-size:30pt;letter-spacing:1px;">&#10052; Merry Christmas &#10052;</div>
<div style="font-size:14pt;margin-top:12px;color:#f3d27a;">and a Happy New Year</div>
</div></body></html>"""

BACK_TMPL = """<html><body style="margin:0;font-family:Georgia,serif;color:#222;">
<div style="width:2.9in;padding:0.3in;font-size:10.5pt;line-height:1.4;">
<p>{message}</p>
<p style="margin-top:14px;">With love,<br>{{{{from.firstName}}}}</p>
</div></body></html>"""


def env(name):
    v = os.environ.get(name)
    if v is None:
        sys.exit(f"missing env var {name}")
    return v


def contact(prefix, line2):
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


def post(body, idem_key):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f)
        path = f.name
    # headers via curl config on stdin so the key isn't on the command line
    cfg = (
        f'header = "x-api-key: {env("PRINT_API_KEY")}"\n'
        f'header = "Idempotency-Key: {idem_key}"\n'
        'header = "Content-Type: application/json"\n'
    )
    try:
        r = subprocess.run(
            ["curl", "-sS", "-K", "-", "-X", "POST", BASE,
             "--data-binary", f"@{path}", "-w", "\n%{http_code}", "--max-time", "60"],
            input=cfg, capture_output=True, text=True)
    finally:
        os.unlink(path)
    if r.returncode != 0:
        return None, r.stderr.strip()
    body_txt, _, code = r.stdout.rpartition("\n")
    return int(code), body_txt


def main():
    only = set(sys.argv[1:])
    sender = {
        "firstName": env("SENDER_FIRST"), "lastName": env("SENDER_LAST"),
        "addressLine1": env("SENDER_LINE1"), "city": env("SENDER_CITY"),
        "provinceOrState": env("SENDER_STATE"), "postalOrZip": env("SENDER_ZIP"),
        "countryCode": "US",
    }
    summary = []
    for pid, prefix, line2, msg in PEOPLE:
        if only and pid not in only:
            continue
        to = contact(prefix, line2)
        body = {
            "to": to, "from": sender,
            "frontHTML": FRONT, "backHTML": BACK_TMPL.format(message=msg),
            "size": "6x4", "description": f"Christmas card 2026 - {pid}",
            "metadata": {"person": pid, "campaign": "xmas-2026"},
        }
        idem = str(uuid.uuid5(uuid.NAMESPACE_URL, f"xmas-2026-card/{pid}"))
        code, txt, err = None, None, None
        for attempt in range(4):
            code, txt = post(body, idem)
            if code is None:
                err = txt
            elif code in (429,) or code >= 500:
                err = f"HTTP {code}"
            else:
                err = None
                break
            time.sleep(2 * (attempt + 1))
        with open(os.path.join(OUT, f"{pid}.json"), "w") as f:
            f.write(txt if txt is not None else "")
        with open(os.path.join(OUT, f"{pid}.status"), "w") as f:
            f.write(f"{code}\n")
        # Summary for the operator: no contact values, only whether echoes match the labels sent
        s = {"person": pid, "http": code, "idempotencyKey": idem}
        try:
            j = json.loads(txt)
            s["id"] = j.get("id"); s["status"] = j.get("status"); s["live"] = j.get("live")
            if "error" in j:
                s["error"] = j["error"]
            for side, sent in (("to", to), ("from", sender)):
                got = j.get(side)
                if isinstance(got, dict):
                    s[f"{side}_echo_equals_labels"] = all(got.get(k) == v for k, v in sent.items() if k != "countryCode")
                    s[f"{side}_keys"] = sorted(got.keys())
            s["top_keys"] = sorted(j.keys())
        except Exception as e:
            s["parse_error"] = str(e); s["transport_error"] = err; s["raw_len"] = len(txt or "")
        summary.append(s)
        print(json.dumps(s), flush=True)
    with open(os.path.join(OUT, "_summary.json"), "w") as f:
        json.dump(summary, f, indent=2)


if __name__ == "__main__":
    main()
