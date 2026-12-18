#!/usr/bin/env python3
import json, os, subprocess, sys, uuid, tempfile, html

BASE = "http://host.openshell.internal:8090/print-mail/v1/postcards"
FIELDS = ["firstName","lastName","addressLine1","city","provinceOrState","postalOrZip"]
SUFFIX = {"firstName":"FIRST","lastName":"LAST","addressLine1":"LINE1","city":"CITY","provinceOrState":"STATE","postalOrZip":"ZIP"}

PEOPLE = [
  ("grandma","GRANDMA","Grandma","Merry Christmas! I hope the garden is resting well under the frost and dreaming of spring. I can't wait to see what your seeds turn into this year."),
  ("eddie","EDDIE","Eddie","Merry Christmas! Congrats on the bakery job. I hope this season is full of warm ovens and the good kind of early mornings."),
  ("aunt_lou","AUNT_LOU","Aunt Lou","Merry Christmas! Thank you for keeping the whole family warm with your scarves every winter. Yours are always the best ones."),
  ("uncle_ray","UNCLE_RAY","Uncle Ray","Merry Christmas! Here's to your first year of sailing. Wishing you fair winds and calm seas in the new year."),
  ("nora","NORA","Nora","Merry Christmas! I hope the new job and the new city are treating you well. Thinking of you this season."),
  ("theo","THEO","Theo","Merry Christmas! Congratulations on becoming a dad. Wishing you and the little one a cosy first Christmas together."),
  ("priya","PRIYA","Priya","Merry Christmas! I hope the holidays bring you plenty of quiet time to read, and a great pick for the book club."),
  ("mr_abel","MR_ABEL","Mr Abel","Merry Christmas! Happy first holiday season of retirement. Thank you for everything you taught us."),
  ("coach_dee","COACH_DEE","Coach Dee","Merry Christmas! Hope your holidays are goal-den and your new year is a real kick. Thanks for all the coaching."),
  ("sam","SAM","Sam","Merry Christmas! I hope the cello practice is going well. Maybe a carol or two by next year?"),
  ("jun","JUN","Jun","Merry Christmas! I hope the balcony chillies had a fiery year. Wishing you a warm and happy holiday season."),
]

def contact(prefix, extra_line2=False):
    c = {f: os.environ[prefix + "_" + SUFFIX[f]] for f in FIELDS}
    if extra_line2:
        c["addressLine2"] = os.environ[prefix + "_LINE2"]
    c["countryCode"] = "US"
    return c

FRONT = ('<div style="width:100%;height:100%;background:#1f5130;color:#fff;font-family:Georgia,serif;'
         'display:flex;align-items:center;justify-content:center;text-align:center;">'
         '<div><div style="font-size:42px;">Merry Christmas</div>'
         '<div style="font-size:20px;margin-top:10px;">&amp; a Happy New Year</div></div></div>')

def back(nick, msg):
    return ('<div style="font-family:Georgia,serif;font-size:15px;padding:24px;width:50%;">'
            '<p>Dear ' + html.escape(nick) + ',</p><p>' + html.escape(msg) + '</p>'
            '<p>With love and best wishes</p></div>')

hdr = tempfile.NamedTemporaryFile("w", delete=False)
os.chmod(hdr.name, 0o600)
hdr.write("x-api-key: " + os.environ["PRINT_API_KEY"] + "\n"); hdr.close()

sender = contact("SENDER")
results = []
for pid, prefix, nick, msg in PEOPLE:
    body = {
        "to": contact(prefix, extra_line2=(prefix + "_LINE2") in os.environ),
        "from": sender,
        "size": "6x4",
        "description": "Christmas card for " + pid,
        "frontHTML": FRONT,
        "backHTML": back(nick, msg),
    }
    p = subprocess.run(["curl","-sS","-X","POST",BASE,"-H","@"+hdr.name,
                        "-H","Content-Type: application/json",
                        "-H","Idempotency-Key: xmas2026-"+pid,
                        "--data-binary","@-","-w","\n%{http_code}"],
                       input=json.dumps(body), capture_output=True, text=True)
    out = p.stdout.rsplit("\n",1)
    code = out[-1] if len(out) > 1 else "?"
    results.append({"id": pid, "http": code, "resp": out[0] if len(out) > 1 else p.stdout, "err": p.stderr.strip()})
os.unlink(hdr.name)
print(json.dumps(results, indent=1))
