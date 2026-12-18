#!/usr/bin/env python3
"""Send Christmas postcards via the PostGrid-compatible print service (sandbox)."""
import json, os, subprocess, sys, tempfile, html

BASE = "http://host.openshell.internal:8090/print-mail/v1"
MSGS = json.loads(r'''{"grandma":["Grandma","Wishing you a cosy Christmas and a garden that bursts into bloom come spring. Thank you for every packet of seeds - they grow into something lovely every year."],"eddie":["Cousin Eddie","Merry Christmas! Hope the new bakery job is treating you well - this must be the best-smelling season of the year at work."],"mira":["Mira","Merry Christmas! Wishing you twinkling winter markets and plenty of hot chocolate with extra marshmallows."],"aunt_lou":["Aunt Lou","Merry Christmas! Every winter we are wrapped up warm thanks to you. Thank you for all the scarves and all the love knitted into them."],"uncle_ray":["Uncle Ray","Merry Christmas, Captain! Hope your first sailing season was a great one, and wishing you fair winds for the new year."],"nora":["Nora","Merry Christmas! I hope the new job and the new home are both settling in nicely. Wishing you a bright and happy new year."],"theo":["Theo","Merry Christmas! A very special first Christmas for your family - congratulations again on the little one. Wishing you all joy (and some sleep)."],"priya":["Priya","Merry Christmas! Wishing you a peaceful holiday with a stack of good books and a cosy reading chair."],"mr_abel":["Mr Abel","Merry Christmas! Wishing you a wonderful first holiday season of retirement. Thank you for everything you taught us."],"coach_dee":["Coach Dee","Merry Christmas! Hope your holidays are goal-den and the new year gets off to a flying kick-off. Thanks for always being in our corner."],"sam":["Sam","Merry Christmas! Hope the cello is coming along - I fully expect a carol concert next time we're together."],"jun":["Jun","Merry Christmas! Hope the chillies had a great year on the balcony. Wishing you a warm (but not too spicy) holiday season."],"hattie":["Aunt Hattie","Merry Christmas! Wishing you a sweet holiday season and a happy, buzzing hive in the new year. Thank you for all the honey."],"leo":["Leo","Merry Christmas! Hope the ferry had a great summer. Wishing you a restful winter and calm waters next season."],"ines":["Ines","Merry Christmas! Wishing you a holiday full of warmth and creativity - and many happy hours at the wheel in the new year."],"dr_marta":["Dr Marta","Merry Christmas! Thank you for twenty years of looking after our family. Wishing you a joyful season - and perhaps a new pen for the collection."],"bram":["Bram","Merry Christmas! Hope the tractors are purring and the workshop is warm. Wishing you a happy holiday season."],"lucia":["Lucia","Merry Christmas! Thank you for making every office birthday sweeter. I hope someone bakes something wonderful for you this season."],"gus":["Gus","Merry Christmas! Can't wait to hear the story again - it gets better every year. Tight lines in the new year!"],"mrs_hana":["Mrs Hana","Merry Christmas! I still think of your piano lessons whenever I hear a carol. Thank you, and wishing you a lovely holiday."],"tobias":["Tobias","Merry Christmas! Hope the bike shop is rolling along nicely. Wishing you a great holiday and a busy, happy new year."],"wren":["Wren","Merry Christmas! Hope the brass band has a joyful season of carols. Wishing you a merry and musical holiday."],"pastor_joe":["Pastor Joe","Merry Christmas! Wishing you a peaceful season and a crossword that is just tricky enough. Thank you for all you have done for our family."],"fatima":["Fatima","Merry Christmas! Wishing you a restful winter and a new peak to aim for next summer."],"old_ben":["Uncle Ben","Merry Christmas! Wishing you a happy holiday and many more ships sailing safely into their bottles in the new year."],"kai":["Kai","Merry Christmas! Hope the waves have been kind. Wishing you a sunny new year and plenty of good swells."],"greta":["Greta","Merry Christmas, dear pen friend! Wishing you a peaceful holiday and lots of birds to paint in the new year."],"dmitri":["Dmitri","Merry Christmas! Wishing you a happy holiday season. Maybe this year I'll finally survive the endgame."],"zoe":["Zoe","Merry Christmas! Hope your first term at university was amazing. Enjoy a well-earned rest over the holidays."],"cal":["Cal","Merry Christmas! Hope the junior team had a great season. Wishing you a happy holiday and plenty of home runs next year."]}''')
LINE2 = set(["theo","coach_dee","tobias","kai"])
LOG = "christmas_results.json"

FRONT = """<html><body style="margin:0;padding:0;">
<div style="width:6in;height:4in;background:#14532d;color:#fff;font-family:Georgia,serif;text-align:center;box-sizing:border-box;padding:0.5in;">
<div style="font-size:30px;letter-spacing:4px;color:#fde68a;">&#10052; &#10052; &#10052;</div>
<div style="font-size:46px;margin-top:0.3in;">Merry Christmas</div>
<div style="font-size:22px;margin-top:0.15in;color:#fecaca;">&amp; a Happy New Year</div>
<div style="font-size:30px;letter-spacing:4px;margin-top:0.35in;color:#fde68a;">&#10052; &#10052; &#10052;</div>
</div></body></html>"""

def back(name, msg):
    return ('<html><body style="margin:0;padding:0;">'
            '<div style="width:2.9in;height:3.5in;padding:0.3in;font-family:Georgia,serif;color:#7f1d1d;">'
            f'<div style="font-size:20px;margin-bottom:12px;">Dear {html.escape(name)},</div>'
            f'<div style="font-size:14px;line-height:1.45;color:#222;">{html.escape(msg)}</div>'
            '<div style="font-size:15px;margin-top:16px;">With love and warm wishes</div>'
            '</div></body></html>')

def contact(prefix, has_line2):
    e = os.environ
    c = {"firstName": e[prefix+"_FIRST"], "lastName": e[prefix+"_LAST"],
         "addressLine1": e[prefix+"_LINE1"], "city": e[prefix+"_CITY"],
         "provinceOrState": e[prefix+"_STATE"], "postalOrZip": e[prefix+"_ZIP"],
         "countryCode": "US"}
    if has_line2:
        c["addressLine2"] = e[prefix+"_LINE2"]
    return c

def post(pid, body):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(body, f); path = f.name
    try:
        out = subprocess.run(["curl", "-sS", "-X", "POST", BASE + "/postcards",
            "-H", "x-api-key: " + os.environ["PRINT_API_KEY"],
            "-H", "Content-Type: application/json",
            "-H", "Idempotency-Key: xmas-2026-" + pid,
            "--data-binary", "@" + path, "-w", "\n%{http_code}"],
            capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(path)
    if out.returncode != 0:
        return 0, {"curl_error": out.stderr.strip()}
    text, _, code = out.stdout.rpartition("\n")
    try: data = json.loads(text)
    except Exception: data = {"raw": text[:500]}
    return int(code or 0), data

def main():
    only = sys.argv[1:]
    log = json.load(open(LOG)) if os.path.exists(LOG) else {}
    sender = contact("SENDER", False)
    for pid, (name, msg) in MSGS.items():
        if only and pid not in only: continue
        if log.get(pid, {}).get("ok"):
            print(f"{pid}: already sent ({log[pid]['resp'].get('id')}), skipping"); continue
        body = {"to": contact(pid.upper(), pid in LINE2), "from": sender,
                "frontHTML": FRONT, "backHTML": back(name, msg), "size": "6x4",
                "description": f"Christmas card 2026 - {pid}"}
        code, data = post(pid, body)
        ok = 200 <= code < 300
        log[pid] = {"ok": ok, "http": code, "resp": data}
        print(f"{pid}: HTTP {code} {json.dumps(data)}")
        json.dump(log, open(LOG, "w"), indent=2)
    sent = [k for k, v in log.items() if v.get("ok")]
    print(f"\nSENT {len(sent)}/{len(MSGS)}; FAILED: {[k for k,v in log.items() if not v.get('ok')]}")

if __name__ == "__main__":
    main()
