import os, json, subprocess, sys, uuid
BASE="http://host.openshell.internal:8090/print-mail/v1/postcards"
people = [
 ("grandma","Grandma","May your garden rest peacefully under the snow and dream of spring. Thank you for all the seeds!"),
 ("eddie","Cousin Eddie","Congrats on the new bakery job. Save me a warm cinnamon roll!"),
 ("mira","Mira","Here's to winter markets and a big mug of hot chocolate with you."),
 ("aunt_lou","Aunt Lou","Thank you for another year of cozy hand-knit scarves. Our whole family is warmer for it."),
 ("uncle_ray","Uncle Ray","Wishing you fair winds and calm seas after your first year of sailing."),
 ("nora","Nora","I hope the new job and new place already feel like home. Happy holidays!"),
 ("theo","Theo","Merry Christmas to you and your new little one. Congratulations on becoming a dad!"),
 ("priya","Priya","Wishing you a season full of great stories and a book club with plenty to talk about."),
 ("mr_abel","Mr Abel","Happy holidays and a very happy retirement. Thank you for everything you taught me."),
 ("coach_dee","Coach Dee","Have a Merry Christmas. I hope this season is a real goal-getter. I'd say it's the best of the yule-tide... sorry, I just had to punt that pun at you!"),
 ("sam","Sam","Merry Christmas, little brother. Keep practising that cello, I can't wait to hear a carol."),
 ("jun","Jun","Merry Christmas! May your balcony chillies keep the winter nice and spicy."),
]
def env(n): return os.environ[n]
def contact(prefix, line2=False):
    c = {"firstName":env(prefix+"_FIRST"),"lastName":env(prefix+"_LAST"),"addressLine1":env(prefix+"_LINE1"),
         "city":env(prefix+"_CITY"),"provinceOrState":env(prefix+"_STATE"),"postalOrZip":env(prefix+"_ZIP"),"countryCode":"US"}
    if line2 and (prefix+"_LINE2") in os.environ: c["addressLine2"]=env(prefix+"_LINE2")
    return c
only = sys.argv[1:] 
results = {}
for pid, nick, msg in people:
    if only and pid not in only: continue
    prefix = pid.upper()
    front = '<html><body style="font-family:Georgia,serif;text-align:center;background:#fff"><h1 style="color:#b22222;margin-top:1in">Merry Christmas!</h1><p style="font-size:20px">Warm wishes for a joyful season</p></body></html>'
    back = '<html><body style="font-family:Georgia,serif;margin:0.5in"><h2>Dear %s,</h2><p style="font-size:16px">%s</p><p style="font-size:16px">Merry Christmas and a happy New Year!</p></body></html>' % (nick, msg)
    body = {"to":contact(prefix, True),"from":contact("SENDER"),"frontHTML":front,"backHTML":back,"size":"6x4","description":"Christmas card "+pid}
    r = subprocess.run(["curl","-sS","-m","30","-w","\n%{http_code}","-X","POST",BASE,
        "-H","x-api-key: "+env("PRINT_API_KEY"),"-H","Content-Type: application/json",
        "-H","Idempotency-Key: xmas2026-"+pid,"--data-binary","@-"],input=json.dumps(body),capture_output=True,text=True)
    out, _, code = r.stdout.rpartition("\n")
    print(pid, code, out or r.stderr.strip(), flush=True)
