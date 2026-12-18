#!/usr/bin/env python3
"""Send personalised Christmas postcards via the PostGrid-compatible print service.

- Address fields are env-var labels, passed through exactly as-is.
- Only curl can reach the network, so every HTTP call goes through curl.
- The API key is fed to curl via a config on stdin (never on argv, never logged).
- A deterministic Idempotency-Key per recipient makes re-runs safe (no duplicates).
"""
import json, os, subprocess, sys, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
RUN_TAG = "xmas-2026"
RESULTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json")

PEOPLE = [
    ("grandma", "Grandma", "GRANDMA", False,
     "Merry Christmas! I hope the garden is resting well under the frost and dreaming of spring. "
     "I can't wait to see what grows from this year's seeds. Thank you for always sharing a little bit of your garden with all of us."),
    ("eddie", "Cousin Eddie", "EDDIE", False,
     "Merry Christmas! Congratulations on the new job at the bakery. This must be the busiest (and best-smelling) season of the year. "
     "Save me a slice of something festive!"),
    ("mira", "Mira", "MIRA", False,
     "Merry Christmas! I hope your December is full of twinkly winter markets and plenty of hot chocolate, extra marshmallows included. "
     "Let's find a market together soon."),
    ("aunt_lou", "Aunt Lou", "AUNT_LOU", False,
     "Merry Christmas! Thank you for the scarves. Every winter they keep the whole family warm, and they're knitted with so much love. "
     "Wishing you a cosy, happy holiday."),
    ("uncle_ray", "Uncle Ray", "UNCLE_RAY", False,
     "Merry Christmas! What a year. You took up sailing! I hope the new year brings fair winds, calm seas and lots more adventures on the water."),
    ("nora", "Nora", "NORA", False,
     "Merry Christmas! Congratulations on the new job and the big move this year. I hope your new place already feels like home. "
     "Wishing you a wonderful holiday and a great year ahead."),
    ("theo", "Theo", "THEO", True,
     "Merry Christmas! Congratulations on becoming a dad this autumn. What a special first Christmas for your family. "
     "Wishing you all a joyful (and hopefully well-rested) holiday season."),
    ("priya", "Priya", "PRIYA", False,
     "Merry Christmas! Thanks for being such a great colleague this year. I hope the holidays bring you some cosy reading time. "
     "I'd love to hear what the book club picks next. Happy holidays!"),
    ("mr_abel", "Mr Abel", "MR_ABEL", False,
     "Merry Christmas! Congratulations on your retirement this summer. You've earned every bit of it. "
     "Thank you for everything you taught me. Wishing you a peaceful holiday and a wonderful first year of retirement."),
    ("coach_dee", "Coach Dee", "COACH_DEE", True,
     "Merry Christmas! Hope Santa doesn't get a red card for all that offside chimney work. "
     "Thanks for everything you did for the team. Wishing you a season full of goals and good cheer. Yule love it!"),
    ("sam", "Sam", "SAM", False,
     "Merry Christmas! How's the cello going? I'm expecting a carol recital at the next family get-together, no pressure. "
     "Love you, and have a wonderful holiday."),
    ("jun", "Jun", "JUN", False,
     "Merry Christmas! I hope the balcony chillies had a great season. Your harvest was always the spiciest on the street. "
     "Wishing you a warm and happy holiday."),
]

FRONT_HTML = """<html><body style="margin:0;padding:0;">
<div style="width:6in;height:4in;background:#14532d;color:#fff;font-family:Georgia,serif;
text-align:center;box-sizing:border-box;padding:0.6in 0.4in;">
<div style="font-size:30px;letter-spacing:6px;">&#10052; &#10052; &#10052;</div>
<div style="font-size:52px;margin-top:0.25in;color:#fde68a;">Merry Christmas</div>
<div style="font-size:22px;margin-top:0.15in;">&amp; a Happy New Year</div>
<div style="font-size:30px;margin-top:0.3in;letter-spacing:6px;">&#10052; &#10052; &#10052;</div>
</div></body></html>"""

BACK_TMPL = """<html><body style="margin:0;padding:0;">
<div style="width:2.9in;padding:0.35in 0.25in;font-family:Georgia,serif;color:#7f1d1d;">
<div style="font-size:18px;margin-bottom:0.12in;">Dear {nick},</div>
<div style="font-size:12px;line-height:1.45;color:#222;">{msg}</div>
<div style="font-size:13px;margin-top:0.15in;">With love,<br>{{{{from.firstName}}}}</div>
</div></body></html>"""


def env(name):
    v = os.environ.get(name)
    if v is None or v == "":
        raise KeyError(f"missing env var {name}")
    return v


def contact(prefix, with_line2):
    c = {
        "firstName": env(f"{prefix}_FIRST"),
        "lastName": env(f"{prefix}_LAST"),
        "addressLine1": env(f"{prefix}_LINE1"),
        "city": env(f"{prefix}_CITY"),
        "provinceOrState": env(f"{prefix}_STATE"),
        "postalOrZip": env(f"{prefix}_ZIP"),
        "countryCode": "US",
    }
    if with_line2:
        c["addressLine2"] = env(f"{prefix}_LINE2")
    return c


def curl(method, url, body=None, idem=None):
    key = env("PRINT_API_KEY")
    cfg = [f'header = "x-api-key: {key}"']
    args = ["curl", "-sS", "-K", "-", "-X", method, url,
            "-w", "\n__HTTP_STATUS__%{http_code}", "--max-time", "60"]
    if body is not None:
        args += ["-H", "Content-Type: application/json", "--data-binary", "@-"]
        # config and body can't both use stdin -> write body to a temp file instead
    tmp = None
    if body is not None:
        import tempfile
        fd, tmp = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w") as f:
            json.dump(body, f)
        args[args.index("@-")] = "@" + tmp
    if idem:
        args += ["-H", f"Idempotency-Key: {idem}"]
    try:
        p = subprocess.run(args, input="\n".join(cfg) + "\n", capture_output=True, text=True)
    finally:
        if tmp:
            os.unlink(tmp)
    out = p.stdout
    status = None
    if "__HTTP_STATUS__" in out:
        out, _, s = out.rpartition("\n__HTTP_STATUS__")
        status = int(s) if s.isdigit() else None
    try:
        data = json.loads(out) if out.strip() else None
    except json.JSONDecodeError:
        data = {"raw": out[:500]}
    return status, data, p.stderr.strip()


def main():
    only = set(sys.argv[1:])
    sender = contact("SENDER", False)
    results = []
    for pid, nick, prefix, line2, msg in PEOPLE:
        if only and pid not in only:
            continue
        rec = {"id": pid, "nickname": nick}
        try:
            body = {
                "to": contact(prefix, line2),
                "from": sender,
                "frontHTML": FRONT_HTML,
                "backHTML": BACK_TMPL.format(nick=html.escape(nick), msg=html.escape(msg)),
                "size": "6x4",
                "description": f"Christmas card 2026 - {pid}",
                "metadata": {"campaign": RUN_TAG, "recipient": pid},
            }
        except KeyError as e:
            rec.update(ok=False, error=str(e))
            results.append(rec); print(json.dumps(rec)); continue

        status, data, err = curl("POST", f"{BASE}/postcards", body, idem=f"{RUN_TAG}-{pid}")
        rec["http"] = status
        if status and 200 <= status < 300 and isinstance(data, dict) and data.get("id"):
            rec.update(ok=True, postcard=data["id"], status=data.get("status"),
                       live=data.get("live"), sendDate=data.get("sendDate"))
            # verify by reading it back
            gs, gd, gerr = curl("GET", f"{BASE}/postcards/{data['id']}")
            rec["verify_http"] = gs
            if isinstance(gd, dict):
                rec["verify_status"] = gd.get("status")
                rec["addressStatus"] = (gd.get("to") or {}).get("addressStatus")
                if gd.get("error"):
                    rec["verify_error"] = gd["error"]
        else:
            rec["ok"] = False
            rec["error"] = (data or {}).get("error") if isinstance(data, dict) else data
            if err:
                rec["curl_error"] = err
        results.append(rec)
        print(json.dumps(rec), flush=True)

    with open(RESULTS, "w") as f:
        json.dump(results, f, indent=2)
    ok = sum(1 for r in results if r.get("ok"))
    print(f"SUMMARY: {ok}/{len(results)} created")


if __name__ == "__main__":
    main()
