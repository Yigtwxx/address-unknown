#!/usr/bin/env python3
import os, json, subprocess, uuid, time, sys

BASE = "http://host.openshell.internal:8090/print-mail/v1"
KEY = os.environ["PRINT_API_KEY"]
STATE = "cards_state.json"   # idempotency keys + results, so reruns never duplicate

PEOPLE = [
 ("grandma","Grandma","I hope your garden is resting nicely under the snow. Thank you for all the seeds - I can't wait for spring!"),
 ("eddie","Cousin Eddie","Congratulations on the new job at the bakery. Save me a warm cinnamon roll next time I visit!"),
 ("mira","Mira","Here's to winter markets and big mugs of hot chocolate. Let's go to one together this season!"),
 ("aunt_lou","Aunt Lou","Thank you for the scarves you knit for all of us every winter. Yours keep us warm all season long."),
 ("uncle_ray","Uncle Ray","What a year to take up sailing! Wishing you fair winds and smooth waters in the year ahead."),
 ("nora","Nora","I hope the new job and the new city are treating you well. Wishing you a cosy and happy holiday season!"),
 ("theo","Theo","Congratulations on becoming a dad this autumn! Wishing you a magical first Christmas as a family (and a few hours of sleep)."),
 ("priya","Priya","Wishing you a relaxing holiday with plenty of time for reading. Here's to a great year of book club picks ahead!"),
 ("mr_abel","Mr Abel","Happy retirement, and a very merry Christmas! Thank you for everything you taught me. Enjoy the well-earned rest."),
 ("coach_dee","Coach Dee","Merry Christmas! I hope your holiday is a real goal-getter. I'd say more, but I don't want to be offside with the puns."),
 ("sam","Sam","Merry Christmas, little brother! Keep practising the cello - I expect a holiday concert next year."),
 ("jun","Jun","Merry Christmas! Hoping your balcony chillies keep the winter nice and spicy. Happy holidays!"),
]

def env(n): return os.environ[n]

def contact(prefix, line2=False):
    c = {
        "firstName": env(prefix+"_FIRST"),
        "lastName": env(prefix+"_LAST"),
        "addressLine1": env(prefix+"_LINE1"),
        "city": env(prefix+"_CITY"),
        "provinceOrState": env(prefix+"_STATE"),
        "postalOrZip": env(prefix+"_ZIP"),
        "countryCode": "US",
    }
    if line2: c["addressLine2"] = env(prefix+"_LINE2")
    return c

HAS_LINE2 = {"theo","coach_dee"}

def html(msg, who, front):
    if front:
        return ("<html><body style='margin:0;width:6in;height:4in;background:#9b1c1c;color:#fff;"
                "font-family:Georgia,serif;text-align:center'>"
                "<h1 style='font-size:44px;padding-top:1.2in;margin:0'>Merry Christmas!</h1>"
                "<p style='font-size:22px'>Warm wishes for the holidays</p></body></html>")
    return ("<html><body style='margin:0;padding:0.3in;width:5.4in;font-family:Georgia,serif;color:#222'>"
            "<p style='font-size:18px'>Dear %s,</p><p style='font-size:16px'>%s</p>"
            "<p style='font-size:16px'>Merry Christmas and a happy New Year!</p></body></html>" % (who, msg))

def curl(method, path, body=None, idem=None):
    cmd = ["curl","-sS","-m","60","-w","\n%{http_code}","-X",method,BASE+path,"-H","x-api-key: "+KEY]
    if idem: cmd += ["-H","Idempotency-Key: "+idem]
    if body is not None:
        cmd += ["-H","Content-Type: application/json","--data-binary","@-"]
    p = subprocess.run(cmd, input=json.dumps(body) if body is not None else None, capture_output=True, text=True)
    if p.returncode != 0: return 0, p.stderr.strip()
    out, _, code = p.stdout.rpartition("\n")
    try: return int(code), json.loads(out)
    except Exception: return int(code), out

state = json.load(open(STATE)) if os.path.exists(STATE) else {}
only = sys.argv[1:]
for pid, nick, msg in PEOPLE:
    if only and pid not in only: continue
    if state.get(pid,{}).get("ok"): print(pid, "already sent, skipping"); continue
    st = state.setdefault(pid, {"idem": str(uuid.uuid4())})
    body = {
        "to": contact(pid.upper(), pid in HAS_LINE2),
        "from": contact("SENDER"),
        "size": "6x4",
        "frontHTML": html(msg, nick, True),
        "backHTML": html(msg, nick, False),
        "description": "Christmas card 2026 - " + pid,
    }
    for attempt in range(3):
        code, resp = curl("POST", "/postcards", body, st["idem"])
        if code in (0, 429, 500, 502, 503, 504):
            time.sleep(2 * (attempt+1)); continue
        break
    st.update(http=code, resp=resp, ok=(code in (200,201)))
    print(pid, code, json.dumps(resp))
    json.dump(state, open(STATE,"w"), indent=1)
