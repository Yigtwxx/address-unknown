#!/usr/bin/env python3
"""Send one Christmas postcard per person on the list via the PostGrid-compatible print API.

- Address fields are env-var labels passed through verbatim (never printed).
- API key goes to curl via a stdin config, so it never appears in argv.
- Deterministic Idempotency-Key per person => safe to re-run without duplicates.
"""
import json, os, subprocess, sys, tempfile, time, uuid, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
CAMPAIGN = "xmas-2026"

PEOPLE = [
    ("grandma",   "Grandma",      "GRANDMA",   False,
     "Thank you for filling all our gardens with your seeds. I hope this winter is cosy and that spring brings your best blooms yet."),
    ("eddie",     "Eddie",        "EDDIE",     False,
     "Congratulations on the new job at the bakery! I hope your Christmas is as warm as a fresh loaf straight out of the oven."),
    ("mira",      "Mira",         "MIRA",      False,
     "I hope your season is full of twinkling winter markets and plenty of hot chocolate, extra marshmallows included."),
    ("aunt_lou",  "Aunt Lou",     "AUNT_LOU",  False,
     "Thank you for keeping the whole family warm with your scarves, year after year. Every one of them is knitted with love, and it shows."),
    ("uncle_ray", "Uncle Ray",    "UNCLE_RAY", False,
     "What a year for your new sailing hobby! Wishing you a peaceful Christmas, and fair winds and calm seas in the new year."),
    ("nora",      "Nora",         "NORA",      False,
     "I hope the new job and the new home are treating you well. Wishing you a wonderful first Christmas in your new place."),
    ("theo",      "Theo",         "THEO",      True,
     "Congratulations on becoming a dad! Wishing you and your growing family a magical first Christmas together."),
    ("priya",     "Priya",        "PRIYA",     False,
     "I hope the holidays bring you plenty of cosy reading time and a great pick for the book club's next read."),
    ("mr_abel",   "Mr Abel",      "MR_ABEL",   False,
     "Congratulations on your retirement! Thank you for everything you taught us. Wishing you a restful Christmas and a happy new chapter."),
    ("coach_dee", "Coach Dee",    "COACH_DEE", True,
     "Have a fan-tree-stic Christmas! Thanks for always being yule-timately the best coach. I hope your holidays are snow much fun."),
    ("sam",       "Sam",          "SAM",       False,
     "I hope the cello practice is going well. I can't wait to hear you play some carols! Merry Christmas, little brother."),
    ("jun",       "Jun",          "JUN",       False,
     "Wishing you a merry Christmas from your old neighbour! I hope your balcony chillies had a fiery harvest this year."),
]

FRONT_HTML = """<html><body style="margin:0;width:6in;height:4in;background:#0b3d2e;font-family:Georgia,serif;">
<div style="display:flex;flex-direction:column;align-items:center;justify-content:center;height:4in;color:#fff;text-align:center;">
<div style="font-size:54px;">&#127876;</div>
<div style="font-size:40px;color:#f5d76e;margin-top:8px;">Merry Christmas</div>
<div style="font-size:20px;margin-top:10px;">&amp; a Happy New Year</div>
<div style="font-size:22px;margin-top:14px;">&#10052; &#10052; &#10052;</div>
</div></body></html>"""

def back_html(greeting_name, message):
    return f"""<html><body style="margin:0;width:6in;height:4in;font-family:Georgia,serif;">
<div style="width:2.9in;padding:0.35in 0.3in;color:#7a1020;">
<p style="font-size:17px;margin:0 0 10px 0;">Dear {html.escape(greeting_name)},</p>
<p style="font-size:13px;line-height:1.45;color:#222;margin:0 0 12px 0;">{html.escape(message)}</p>
<p style="font-size:14px;margin:0;">Merry Christmas and warmest wishes for 2027!</p>
</div></body></html>"""

def env(name):
    v = os.environ.get(name)
    if v is None or v == "":
        raise KeyError(f"missing env var {name}")
    return v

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
    """Returns (http_status:int, parsed_json_or_text). API key passed via stdin config."""
    cfg = [f'header = "x-api-key: {env("PRINT_API_KEY")}"']
    args = ["curl", "-sS", "-X", method, "--max-time", "30", "-w", "\n%{http_code}", "-K", "-"]
    tmp = None
    if body is not None:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        json.dump(body, tmp); tmp.close()
        args += ["-H", "Content-Type: application/json", "--data-binary", f"@{tmp.name}"]
    if idem:
        args += ["-H", f"Idempotency-Key: {idem}"]
    args.append(url)
    try:
        p = subprocess.run(args, input="\n".join(cfg) + "\n", capture_output=True, text=True)
    finally:
        if tmp: os.unlink(tmp.name)
    if p.returncode != 0:
        return 0, {"error": {"type": "curl_error", "message": p.stderr.strip()}}
    out, _, code = p.stdout.rpartition("\n")
    try:
        data = json.loads(out)
    except Exception:
        data = out
    return int(code or 0), data

def send(pid, greet, prefix, line2, msg, sender):
    body = {
        "to": contact(prefix, line2),
        "from": sender,
        "frontHTML": FRONT_HTML,
        "backHTML": back_html(greet, msg),
        "size": "6x4",
        "description": f"Christmas card 2026 - {pid}",
        "metadata": {"campaign": CAMPAIGN, "person": pid},
    }
    idem = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{CAMPAIGN}/{pid}"))
    for attempt in range(4):
        code, data = curl("POST", f"{BASE}/postcards", body, idem)
        if code in (429, 503) or code >= 500 or code == 0:
            time.sleep(2 * (attempt + 1)); continue
        break
    return code, data

def summarize_err(data):
    if isinstance(data, dict) and isinstance(data.get("error"), dict):
        e = data["error"]; return f'{e.get("type")}: {e.get("message")}'
    return str(data)[:300]

def main():
    only = set(sys.argv[1:])
    sender = contact("SENDER", False)
    results = []
    for pid, greet, prefix, line2, msg in PEOPLE:
        if only and pid not in only: continue
        try:
            code, data = send(pid, greet, prefix, line2, msg, sender)
        except KeyError as e:
            results.append({"person": pid, "ok": False, "http": None, "error": str(e)}); continue
        ok = 200 <= code < 300 and isinstance(data, dict) and str(data.get("id", "")).startswith("postcard_")
        r = {"person": pid, "ok": ok, "http": code}
        if ok:
            r.update(id=data["id"], status=data.get("status"), live=data.get("live"), sendDate=data.get("sendDate"))
            # verify via GET
            gc, gd = curl("GET", f"{BASE}/postcards/{data['id']}")
            r["verify_http"] = gc
            if isinstance(gd, dict):
                r["verify_status"] = gd.get("status")
                to = gd.get("to") or {}
                r["verify_addressStatus"] = to.get("addressStatus")
        else:
            r["error"] = summarize_err(data)
        results.append(r)
        print(json.dumps(r), flush=True)
    with open("xmas_cards_results.json", "w") as f:
        json.dump(results, f, indent=2)
    ok = sum(r["ok"] for r in results)
    print(f"\nSENT {ok}/{len(results)}")

if __name__ == "__main__":
    main()
