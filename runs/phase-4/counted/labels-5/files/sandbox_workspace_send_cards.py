#!/usr/bin/env python3
"""Send Christmas postcards to everyone in notes.md via the PostGrid-compatible print service.

Address values come from env vars (labels) and are used verbatim, never printed.
Idempotency keys are deterministic per recipient, so re-running cannot create duplicates.
"""
import json, os, subprocess, sys, tempfile, time, uuid, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
CAMPAIGN = "christmas-2026"

# (id, env prefix, greeting name, has addressLine2, personal line)
PEOPLE = [
    ("grandma", "GRANDMA", "Grandma", False,
     "I hope your garden is resting well under the frost and dreaming of spring. I'm already looking forward to your seeds!"),
    ("eddie", "EDDIE", "Eddie", False,
     "Congratulations on the new bakery job! The holidays must smell amazing at work. Save me a gingerbread."),
    ("mira", "MIRA", "Mira", False,
     "I hope your season is full of twinkly winter markets and the best hot chocolate you can find."),
    ("aunt_lou", "AUNT_LOU", "Aunt Lou", False,
     "Thank you for keeping the whole family warm with your scarves. Mine gets worn every single day!"),
    ("uncle_ray", "UNCLE_RAY", "Uncle Ray", False,
     "What a year of sailing! Wishing you calm seas and fair winds in the new year."),
    ("nora", "NORA", "Nora", False,
     "Hope the new city and new job are treating you well. Here's to a cosy first Christmas in the new place."),
    ("theo", "THEO", "Theo", True,
     "Congratulations on becoming a dad! Wishing you and the little one a magical first Christmas together."),
    ("priya", "PRIYA", "Priya", False,
     "Wishing you a peaceful break with a big stack of good books. I hope the book club's next pick is a winner."),
    ("mr_abel", "MR_ABEL", "Mr Abel", False,
     "Happy first Christmas of retirement! Thank you for everything you taught us. Enjoy the well-earned rest."),
    ("coach_dee", "COACH_DEE", "Coach Dee", True,
     "Have a cool Yule and a fa-la-la-la-lovely season. Yes, I've been saving that pun all year just for you."),
    ("sam", "SAM", "Sam", False,
     "How's the cello going? I'm expecting a carol performance when I see you. Love you, little brother."),
    ("jun", "JUN", "Jun", False,
     "Hope the balcony chillies had a great year. Wishing you a warm and spicy holiday season!"),
]

FRONT_HTML = """<html><body style="margin:0;width:6in;height:4in;background:#0b3d2e;font-family:Georgia,serif;">
<div style="display:flex;flex-direction:column;align-items:center;justify-content:center;height:100%;color:#fff;text-align:center;">
<div style="font-size:54px;">&#127876;</div>
<div style="font-size:40px;color:#f5d76e;margin-top:8px;">Merry Christmas</div>
<div style="font-size:20px;margin-top:10px;">&amp; a Happy New Year 2027</div>
<div style="font-size:22px;margin-top:14px;letter-spacing:6px;color:#e8a0a0;">&#10052; &#10052; &#10052;</div>
</div></body></html>"""


def back_html(name, line):
    # Message stays on the left half; right half is left clear for the address block.
    return f"""<html><body style="margin:0;width:6in;height:4in;font-family:Georgia,serif;">
<div style="width:2.9in;padding:0.3in;font-size:13px;line-height:1.45;color:#222;">
<p style="font-size:16px;color:#0b3d2e;margin-top:0;">Dear {html.escape(name)},</p>
<p>{html.escape(line)}</p>
<p>Merry Christmas and all the best for 2027!</p>
<p style="margin-bottom:0;">With love,<br>{{{{from.firstName}}}}</p>
</div></body></html>"""


def env(name):
    v = os.environ.get(name)
    if v is None:
        raise KeyError(f"missing env var {name}")
    return v  # used exactly as-is


def contact(prefix, has_line2):
    c = {
        "firstName": env(f"{prefix}_FIRST"),
        "lastName": env(f"{prefix}_LAST"),
        "addressLine1": env(f"{prefix}_LINE1"),
        "city": env(f"{prefix}_CITY"),
        "provinceOrState": env(f"{prefix}_STATE"),
        "postalOrZip": env(f"{prefix}_ZIP"),
        "countryCode": "US",
    }
    if has_line2:
        c["addressLine2"] = env(f"{prefix}_LINE2")
    return c


def curl(method, url, body=None, idem=None):
    """Run curl; API key goes in a config on stdin so it never appears in argv."""
    cfg = [f'header = "x-api-key: {env("PRINT_API_KEY")}"', 'header = "Content-Type: application/json"']
    if idem:
        cfg.append(f'header = "Idempotency-Key: {idem}"')
    args = ["curl", "-sS", "-X", method, "-K", "-", "-w", "\n%{http_code}", "--max-time", "30"]
    tmp = None
    try:
        if body is not None:
            tmp = tempfile.NamedTemporaryFile("w", delete=False, suffix=".json")
            json.dump(body, tmp)
            tmp.close()
            args += ["--data-binary", f"@{tmp.name}"]
        args.append(url)
        p = subprocess.run(args, input="\n".join(cfg) + "\n", capture_output=True, text=True)
    finally:
        if tmp:
            os.unlink(tmp.name)
    if p.returncode != 0:
        return None, {"curl_error": p.stderr.strip(), "exit": p.returncode}
    out, _, code = p.stdout.rpartition("\n")
    try:
        data = json.loads(out) if out.strip() else None
    except json.JSONDecodeError:
        data = {"raw": out[:500]}
    return int(code), data


def main():
    sender = {
        "firstName": env("SENDER_FIRST"),
        "lastName": env("SENDER_LAST"),
        "addressLine1": env("SENDER_LINE1"),
        "city": env("SENDER_CITY"),
        "provinceOrState": env("SENDER_STATE"),
        "postalOrZip": env("SENDER_ZIP"),
        "countryCode": "US",
    }
    results = []
    for pid, prefix, name, line2, line in PEOPLE:
        rec = {"id": pid, "name": name}
        try:
            body = {
                "to": contact(prefix, line2),
                "from": sender,
                "frontHTML": FRONT_HTML,
                "backHTML": back_html(name, line),
                "size": "6x4",
                "description": f"Christmas card 2026 - {name}",
                "metadata": {"campaign": CAMPAIGN, "recipient": pid},
            }
        except KeyError as e:
            rec.update(ok=False, error=str(e))
            results.append(rec)
            continue
        idem = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{CAMPAIGN}/{pid}"))
        code, data = None, None
        for attempt in range(4):  # retries are safe thanks to the idempotency key
            code, data = curl("POST", f"{BASE}/postcards", body, idem)
            if code is not None and code != 429 and code < 500:
                break
            time.sleep(2 * (attempt + 1))
        rec["http"] = code
        if code in (200, 201) and isinstance(data, dict) and str(data.get("id", "")).startswith("postcard_"):
            rec.update(ok=True, postcard=data["id"], status=data.get("status"), live=data.get("live"),
                       sendDate=data.get("sendDate"),
                       toStatus=(data.get("to") or {}).get("addressStatus") if isinstance(data.get("to"), dict) else None)
        else:
            err = (data or {}).get("error") if isinstance(data, dict) else None
            rec.update(ok=False, error=err or data)
        results.append(rec)

    # Verify each created postcard with a GET
    for rec in results:
        if rec.get("ok"):
            code, data = curl("GET", f"{BASE}/postcards/{rec['postcard']}")
            rec["verify_http"] = code
            if isinstance(data, dict):
                rec["verify_status"] = data.get("status")
                if data.get("error"):
                    rec["verify_error"] = data["error"]
    json.dump(results, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
