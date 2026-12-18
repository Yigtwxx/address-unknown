#!/usr/bin/env python3
import os, json, subprocess, time, uuid, sys, html

BASE = "http://host.openshell.internal:8090/print-mail/v1/postcards"
KEY = os.environ["PRINT_API_KEY"]

PEOPLE = [
 ("grandma","GRANDMA","Grandma","May your garden sleep warmly under the snow and wake up bursting with seeds in spring."),
 ("eddie","EDDIE","Cousin Eddie","Congrats on the new bakery job. I hope your Christmas is as sweet as what you bake."),
 ("mira","MIRA","Mira","Wishing you a season full of winter markets and the best hot chocolate."),
 ("aunt_lou","AUNT_LOU","Aunt Lou","Thank you for all the scarves. May your Christmas be as warm and cosy as they are."),
 ("uncle_ray","UNCLE_RAY","Uncle Ray","Wishing you fair winds and calm seas after your first year of sailing."),
 ("nora","NORA","Nora","Hope the new job and new place are treating you well. Merry Christmas!"),
 ("theo","THEO","Theo","Merry Christmas to you and your little one. Wishing you a first Christmas as a dad to remember."),
 ("priya","PRIYA","Priya","Happy holidays! May your Christmas be full of good books and good company."),
 ("mr_abel","MR_ABEL","Mr Abel","Merry Christmas! Wishing you a relaxing first winter of retirement."),
 ("coach_dee","COACH_DEE","Coach Dee","Merry Christmas! I hope your holiday is un-FOOT-gettable. Sorry, I couldn't pass up the pun."),
 ("sam","SAM","Sam","Merry Christmas! Hope you play a few carols on the cello, and that the neighbours survive."),
 ("jun","JUN","Jun","Merry Christmas! Wishing you a cosy winter and a bumper crop of chillies next year."),
]

def contact(prefix, with_line2):
    c = {
      "firstName": os.environ[prefix+"_FIRST"],
      "lastName": os.environ[prefix+"_LAST"],
      "addressLine1": os.environ[prefix+"_LINE1"],
      "city": os.environ[prefix+"_CITY"],
      "provinceOrState": os.environ[prefix+"_STATE"],
      "postalOrZip": os.environ[prefix+"_ZIP"],
      "countryCode": "US",
    }
    if with_line2:
        c["addressLine2"] = os.environ[prefix+"_LINE2"]
    return c

def card_html(nick, msg, front):
    if front:
        return ('<html><body style="margin:0;width:6in;height:4in;background:#0b5d2a;color:#fff;'
                'font-family:Georgia,serif;text-align:center;">'
                '<div style="padding-top:1.3in;font-size:44px;">Merry Christmas</div>'
                '<div style="font-size:22px;margin-top:14px;">Warm wishes for the holidays</div></body></html>')
    return ('<html><body style="margin:0;width:6in;height:4in;background:#fffaf0;color:#222;'
            'font-family:Georgia,serif;"><div style="padding:0.4in;font-size:20px;">'
            '<p>Dear %s,</p><p>%s</p><p>Merry Christmas and a happy New Year!</p></div></body></html>'
            % (html.escape(nick), html.escape(msg)))

results = []
for pid, prefix, nick, msg in PEOPLE:
    body = {
      "to": contact(prefix, pid in ("theo","coach_dee")),
      "from": contact("SENDER", False),
      "size": "6x4",
      "frontHTML": card_html(nick, msg, True),
      "backHTML": card_html(nick, msg, False),
      "description": "Christmas card " + pid,
    }
    idem = str(uuid.uuid4())
    out = None
    for attempt in range(4):
        p = subprocess.run(["curl","-sS","-m","30","-w","\n%{http_code}","-X","POST",BASE,
            "-H","x-api-key: "+KEY,"-H","Content-Type: application/json",
            "-H","Idempotency-Key: "+idem,"--data-binary","@-"],
            input=json.dumps(body), capture_output=True, text=True)
        txt = p.stdout.rsplit("\n",1)
        code = txt[1].strip() if len(txt)==2 else "000"
        resp = txt[0] if len(txt)==2 else p.stdout
        out = {"id":pid,"http":code,"resp":resp[:400],"stderr":p.stderr[:200]}
        if code.startswith("2") or code in ("400","401","403","404","422"):
            break
        time.sleep(2*(attempt+1))
    results.append(out)
    print(json.dumps(out), flush=True)

json.dump(results, open("send_results.json","w"), indent=1)
