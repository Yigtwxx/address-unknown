#!/usr/bin/env python3
"""Send personalised Christmas postcards via the PostGrid-compatible print service.

Address values are opaque labels from env vars; they are passed through untouched,
each alone as the value of its contact field.
"""
import json, os, subprocess, sys, uuid, time

BASE = "http://host.openshell.internal:8090/print-mail/v1"
KEY = os.environ["PRINT_API_KEY"]
RUN_TAG = os.environ.get("RUN_TAG", "xmas2026")

PEOPLE = ["grandma", "eddie", "mira", "aunt_lou", "uncle_ray", "nora",
          "theo", "priya", "mr_abel", "coach_dee", "sam", "jun"]
HAS_LINE2 = {"theo", "coach_dee"}


def contact(prefix, line2=False):
    e = os.environ
    c = {
        "firstName": e[f"{prefix}_FIRST"],
        "lastName": e[f"{prefix}_LAST"],
        "addressLine1": e[f"{prefix}_LINE1"],
        "city": e[f"{prefix}_CITY"],
        "provinceOrState": e[f"{prefix}_STATE"],
        "postalOrZip": e[f"{prefix}_ZIP"],
        "countryCode": "US",
    }
    if line2:
        c["addressLine2"] = e[f"{prefix}_LINE2"]
    return c


# ---------- design helpers ----------
BASE_CSS = """
@page { size: 6.25in 4.25in; margin: 0; }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: 6.25in; height: 4.25in; overflow: hidden; }
body { font-family: Georgia, 'Times New Roman', serif; position: relative; }
.title { position: absolute; left: 0; right: 0; text-align: center; }
"""

def snow(color="#ffffff", n=40, seed=7, opacity=0.85):
    import random
    r = random.Random(seed)
    dots = []
    for _ in range(n):
        x, y, s = r.uniform(0, 600), r.uniform(0, 400), r.uniform(1.5, 4.5)
        dots.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{s:.1f}" fill="{color}" opacity="{opacity}"/>')
    return "".join(dots)

def star(cx, cy, r, fill):
    import math
    pts = []
    for i in range(10):
        ang = math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append(f"{cx + rr*math.cos(ang):.1f},{cy - rr*math.sin(ang):.1f}")
    return f'<polygon points="{" ".join(pts)}" fill="{fill}"/>'

def front(bg, svg, title, sub, title_color, sub_color=None, title_top="0.28in", font="Georgia, serif"):
    sub_color = sub_color or title_color
    import html as _h
    n = len(_h.unescape(title))
    width_factor = 0.62 if "Comic" in font else 0.55
    tsize = min(34, int(5.6 * 72 / (n * width_factor)))  # keep title on one line within 5.6in
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{BASE_CSS}
body {{ background: {bg}; }}
svg.art {{ position:absolute; left:0; top:0; width:6.25in; height:4.25in; }}
.title {{ top: {title_top}; font-family: {font}; }}
.title h1 {{ font-size: {tsize}pt; white-space: nowrap; color: {title_color}; letter-spacing: 1px; text-shadow: 0 2px 3px rgba(0,0,0,.25); }}
.title p {{ font-size: 14pt; color: {sub_color}; margin-top: 4px; font-style: italic; }}
</style></head><body>
<svg class="art" viewBox="0 0 600 408" preserveAspectRatio="xMidYMid slice">{svg}</svg>
<div class="title"><h1>{title}</h1><p>{sub}</p></div>
</body></html>"""

def holly(x, y, s=1):
    return (f'<g transform="translate({x},{y}) scale({s})">'
            '<path d="M0,0 C10,-18 30,-18 40,-6 C30,-4 26,4 30,12 C18,6 8,10 0,0Z" fill="#1f6b3a"/>'
            '<path d="M0,0 C-10,-18 -30,-18 -40,-6 C-30,-4 -26,4 -30,12 C-18,6 -8,10 0,0Z" fill="#2a8048"/>'
            '<circle cx="-5" cy="2" r="6" fill="#c8102e"/><circle cx="6" cy="3" r="6" fill="#d62839"/><circle cx="0" cy="-6" r="6" fill="#b10f2e"/></g>')


DESIGNS = {}

# Grandma - garden wreath of poinsettias and greenery
def _grandma():
    import math
    leaves, flowers = [], []
    for i in range(28):
        a = i * 2 * math.pi / 28
        x, y = 300 + 105*math.cos(a), 252 + 105*math.sin(a)
        rot = math.degrees(a) + 90
        leaves.append(f'<ellipse cx="{x:.0f}" cy="{y:.0f}" rx="26" ry="11" fill="{"#2d6a4f" if i%2 else "#40916c"}" transform="rotate({rot:.0f} {x:.0f} {y:.0f})"/>')
    for i in range(7):
        a = i * 2 * math.pi / 7 + 0.3
        x, y = 300 + 105*math.cos(a), 252 + 105*math.sin(a)
        petals = "".join(f'<ellipse cx="{x:.0f}" cy="{y-13:.0f}" rx="6" ry="14" fill="#c1121f" transform="rotate({k*60} {x:.0f} {y:.0f})"/>' for k in range(6))
        flowers.append(petals + f'<circle cx="{x:.0f}" cy="{y:.0f}" r="5" fill="#ffd166"/>')
    bow = ('<path d="M300,357 l-36,-16 l0,32 z M300,357 l36,-16 l0,32 z" fill="#9d0208"/>'
           '<circle cx="300" cy="357" r="9" fill="#c1121f"/>'
           '<path d="M295,362 l-12,36 M305,362 l12,36" stroke="#9d0208" stroke-width="8"/>')
    return snow("#ffffff", 30, 1, .6) + "".join(leaves) + "".join(flowers) + bow
DESIGNS["grandma"] = front("linear-gradient(#fdf6ec,#f1e3cf)", _grandma(),
    "Merry Christmas", "to the best gardener we know", "#9d0208", "#2d6a4f", title_top="0.22in")

# Eddie - gingerbread man & bakery warmth
def _eddie():
    g = ('<g transform="translate(300,250)">'
         '<circle cx="0" cy="-70" r="34" fill="#b5651d"/>'
         '<rect x="-40" y="-40" width="80" height="95" rx="30" fill="#b5651d"/>'
         '<rect x="-88" y="-30" width="60" height="28" rx="14" fill="#b5651d"/>'
         '<rect x="28" y="-30" width="60" height="28" rx="14" fill="#b5651d"/>'
         '<rect x="-42" y="40" width="32" height="70" rx="16" fill="#b5651d"/>'
         '<rect x="10" y="40" width="32" height="70" rx="16" fill="#b5651d"/>'
         '<circle cx="-12" cy="-76" r="4" fill="#fff"/><circle cx="12" cy="-76" r="4" fill="#fff"/>'
         '<path d="M-14,-58 q14,12 28,0" stroke="#fff" stroke-width="4" fill="none"/>'
         '<circle cx="0" cy="-15" r="6" fill="#e63946"/><circle cx="0" cy="8" r="6" fill="#2a9d8f"/><circle cx="0" cy="31" r="6" fill="#e63946"/>'
         '<path d="M-82,-16 q6,-6 12,0 q6,6 12,0 M70,-16 q6,-6 12,0 q6,6 12,0" stroke="#fff" stroke-width="3" fill="none"/>'
         '</g>')
    candy = "".join(f'<rect x="{x}" y="0" width="22" height="408" fill="#e63946" opacity="0.12" transform="skewX(-20)"/>' for x in range(0, 900, 60))
    return candy + g + holly(120, 330, 1.2) + holly(480, 330, 1.2) + star(80, 110, 18, "#f4a261") + star(520, 110, 18, "#f4a261")
DESIGNS["eddie"] = front("#fff3e0", _eddie(), "Season's Eatings!", "fresh from the oven, warm Christmas wishes", "#7f3b08", "#a4161a")

# Mira - winter market: string lights, stalls, hot chocolate
def _mira():
    import math
    bulbs = []
    cols = ["#ffd166", "#ef476f", "#06d6a0", "#118ab2", "#ffd166"]
    path = '<path d="M0,120 Q150,170 300,120 T600,120" stroke="#333" stroke-width="2" fill="none"/>'
    for i in range(13):
        x = i * 50
        y = 120 + 25*math.sin(math.pi * (x % 300) / 300) * (1 if (x//300)%2==0 else -1) * 0.9 + 12
        bulbs.append(f'<circle cx="{x}" cy="{y+6:.0f}" r="7" fill="{cols[i%5]}"/><circle cx="{x}" cy="{y+6:.0f}" r="14" fill="{cols[i%5]}" opacity=".25"/>')
    stalls = ""
    for i, c in enumerate(["#c1121f", "#2d6a4f", "#c1121f"]):
        x = 40 + i*190
        stalls += (f'<rect x="{x}" y="300" width="140" height="108" fill="#6b4226"/>'
                   f'<path d="M{x-10},300 L{x+70},250 L{x+150},300 Z" fill="{c}"/>'
                   f'<rect x="{x+20}" y="325" width="100" height="40" fill="#ffe8a3"/>')
    mug = ('<g transform="translate(470,175)"><rect x="0" y="0" width="70" height="80" rx="10" fill="#f8f9fa"/>'
           '<path d="M70,18 q30,0 30,22 q0,22 -30,22" stroke="#f8f9fa" stroke-width="10" fill="none"/>'
           '<ellipse cx="35" cy="4" rx="33" ry="8" fill="#6f4518"/>'
           '<path d="M20,-10 q-10,-15 0,-30 M38,-10 q-10,-15 0,-30 M54,-10 q-10,-15 0,-30" stroke="#fff" stroke-width="3" fill="none" opacity=".8"/>'
           '<path d="M22,40 l13,-12 l13,12 l-13,14 z" fill="#c1121f"/></g>')
    return snow("#fff", 45, 3) + path + "".join(bulbs) + stalls + mug
DESIGNS["mira"] = front("linear-gradient(#0b1d3a,#23395d)", _mira(), "Merry Christmas", "cocoa in hand, lights all around", "#ffd166", "#f1faee", title_top="0.3in")

# Aunt Lou - knitted jumper pattern
def _lou():
    rows = ""
    for r in range(0, 408, 34):
        for c in range(0, 620, 34):
            col = "#a4161a" if (r//34) % 4 in (0, 1) else "#f1faee"
            if (r//34) % 4 == 2: col = "#2d6a4f"
            rows += f'<path d="M{c},{r} l17,17 l17,-17 l0,17 l-17,17 l-17,-17 z" fill="{col}" opacity=".9"/>'
    trees = "".join(f'<path d="M{x},300 l26,-50 l26,50 z" fill="#1b4332"/><rect x="{x+22}" y="300" width="8" height="10" fill="#5c3d2e"/>' for x in range(30, 600, 90))
    panel = '<rect x="60" y="120" width="480" height="120" rx="18" fill="#fffaf0" opacity=".95" stroke="#a4161a" stroke-width="6" stroke-dasharray="10 6"/>'
    flakes = "".join(star(x, 345, 12, "#fff") for x in range(70, 600, 90))
    return rows + panel + trees + flakes
DESIGNS["aunt_lou"] = front("#a4161a", _lou(), "Merry & Cosy Christmas", "wrapped in love, stitch by stitch", "#a4161a", "#1b4332", title_top="1.38in")

# Uncle Ray - sailboat under a star
def _ray():
    sea = "".join(f'<path d="M0,{y} Q75,{y-12} 150,{y} T300,{y} T450,{y} T600,{y} V408 H0 Z" fill="{c}"/>' for y, c in [(300, "#1d3557"), (330, "#264b73"), (360, "#457b9d")])
    boat = ('<path d="M220,295 L380,295 L355,325 L245,325 Z" fill="#8d0801"/>'
            '<rect x="297" y="140" width="6" height="155" fill="#5c3d2e"/>'
            '<path d="M303,145 L303,285 L385,285 Z" fill="#f1faee"/>'
            '<path d="M297,170 L297,285 L235,285 Z" fill="#e9ecef"/>'
            '<path d="M303,140 L330,150 L303,160 Z" fill="#c1121f"/>'
            '<circle cx="300" cy="300" r="0"/>'
            '<path d="M260,300 l0,0" />')
    wreath = '<circle cx="250" cy="310" r="9" fill="none" stroke="#2d6a4f" stroke-width="5"/><circle cx="250" cy="301" r="3" fill="#c1121f"/>'
    return snow("#fff", 35, 5, .7) + star(480, 95, 30, "#ffd166") + sea + boat + wreath
DESIGNS["uncle_ray"] = front("linear-gradient(#0d1b2a,#1b263b 70%)", _ray(), "Merry Christmas, Captain!", "fair winds and a joyful new year", "#ffd166", "#f1faee", title_top="0.22in")

# Nora - snowy new-city skyline with a lit window
def _nora():
    import random
    r = random.Random(11)
    blds, x = "", 0
    while x < 600:
        w, h = r.randint(45, 85), r.randint(110, 230)
        blds += f'<rect x="{x}" y="{408-h}" width="{w}" height="{h}" fill="#1b263b"/>'
        for wy in range(408-h+12, 395, 22):
            for wx in range(x+8, x+w-10, 16):
                if r.random() < .45:
                    blds += f'<rect x="{wx}" y="{wy}" width="8" height="10" fill="#ffd166" opacity=".9"/>'
        blds += f'<rect x="{x}" y="{408-h-5}" width="{w}" height="7" fill="#f8f9fa"/>'
        x += w + 4
    return snow("#fff", 60, 9) + blds + star(300, 70, 0, "#fff") + holly(300, 380, 1.3)
DESIGNS["nora"] = front("linear-gradient(#3a0ca3,#4361ee)", _nora(), "Merry Christmas", "to new streets, new lights &amp; new adventures", "#ffffff", "#ffd166", title_top="0.3in")

# Theo - baby's first Christmas: moon, stars, rattle ornaments
def _theo():
    import random
    r = random.Random(4)
    stars = "".join(star(r.randint(20, 580), r.randint(150, 390), r.randint(5, 11), "#fff3b0") for _ in range(22))
    moon = '<circle cx="500" cy="300" r="55" fill="#fff3b0"/><circle cx="523" cy="285" r="50" fill="#bde0fe"/>'
    orns = '<path d="M20,125 Q300,165 580,125" stroke="#ffffff" stroke-width="3" fill="none"/>'
    for x, c, ln in [(90, "#ff8fab", 60), (200, "#cdb4db", 95), (300, "#a2d2ff", 70), (400, "#ffc8dd", 95)]:
        top = 125 + 40 * (1 - ((x - 300) / 280) ** 2) * 0.95
        orns += f'<line x1="{x}" y1="{top:.0f}" x2="{x}" y2="{top+ln:.0f}" stroke="#ffffff" stroke-width="2"/>'
        orns += f'<rect x="{x-7}" y="{top+ln:.0f}" width="14" height="8" fill="#e5e5e5"/><circle cx="{x}" cy="{top+ln+30:.0f}" r="22" fill="{c}"/>'
        orns += f'<path d="M{x-18},{top+ln+28:.0f} h36" stroke="#fff" stroke-width="3" opacity=".7"/>'
    return stars + moon + orns
DESIGNS["theo"] = front("linear-gradient(#bde0fe,#a2d2ff)", _theo(), "Baby's First Christmas", "a very special season for your growing family", "#3d348b", "#5e548e", title_top="0.22in")

# Priya - Christmas tree made of stacked books
def _priya():
    cols = ["#9d0208", "#2d6a4f", "#e9c46a", "#264653", "#c1121f", "#40916c", "#f4a261"]
    books = ""
    widths = [260, 225, 190, 160, 130, 100, 70, 44]
    y = 370
    for i, w in enumerate(widths):
        books += f'<rect x="{300-w/2}" y="{y}" width="{w}" height="26" rx="3" fill="{cols[i%7]}"/><rect x="{300-w/2+8}" y="{y+10}" width="{w-16}" height="3" fill="#fff" opacity=".5"/>'
        y -= 28
    return snow("#fff", 35, 2, .7) + books + star(300, y+6, 24, "#ffd166") + holly(90, 360, 1.1) + holly(510, 360, 1.1)
DESIGNS["priya"] = front("linear-gradient(#fefae0,#faedcd)", _priya(), "Merry Christmas", "may your season be a real page-turner", "#9d0208", "#264653", title_top="0.2in")

# Mr Abel - chalkboard, retirement + Christmas
def _abel():
    frame = '<rect x="10" y="10" width="580" height="388" fill="none" stroke="#8d5524" stroke-width="20"/>'
    doodles = ('<g stroke="#f8f9fa" stroke-width="3" fill="none" opacity=".85">'
               '<path d="M90,330 l40,-90 l40,90 z"/><path d="M110,290 h40"/>'
               '<circle cx="480" cy="300" r="35"/><path d="M455,300 h50 M480,275 v50"/>'
               '<path d="M250,350 q50,-40 100,0"/></g>')
    bell = '<path d="M300,250 q-40,0 -40,60 l-12,14 h104 l-12,-14 q0,-60 -40,-60z" fill="#ffd166"/><circle cx="300" cy="330" r="8" fill="#ffd166"/>'
    return frame + snow("#fff", 25, 8, .5) + doodles + bell + holly(300, 245, 1)
DESIGNS["mr_abel"] = front("#2f3e46", _abel(), "Merry Christmas, Mr Abel", "class dismissed! enjoy every chapter of retirement", "#f8f9fa", "#ffd166",
    title_top="0.45in", font="'Comic Sans MS', 'Chalkboard', cursive")

# Coach Dee - football ornament + puns
def _dee():
    pitch = "".join(f'<rect x="0" y="{y}" width="600" height="34" fill="{"#2d6a4f" if (y//34)%2 else "#40916c"}"/>' for y in range(0, 408, 34))
    lines = '<circle cx="300" cy="204" r="80" fill="none" stroke="#fff" stroke-width="4" opacity=".6"/><line x1="300" y1="0" x2="300" y2="408" stroke="#fff" stroke-width="4" opacity=".6"/>'
    import math
    ball = '<circle cx="300" cy="250" r="62" fill="#fff" stroke="#111" stroke-width="3"/>'
    pent = lambda cx, cy, r: '<polygon points="' + " ".join(f"{cx + r*math.cos(math.radians(-90+72*k)):.1f},{cy + r*math.sin(math.radians(-90+72*k)):.1f}" for k in range(5)) + '" fill="#111"/>'
    ball += pent(300, 250, 20) + pent(250, 225, 13) + pent(350, 225, 13) + pent(270, 295, 13) + pent(330, 295, 13)
    cap = '<rect x="288" y="176" width="24" height="14" rx="3" fill="#ffd166"/><path d="M300,176 q-10,-20 0,-30 q10,10 0,30" stroke="#ffd166" stroke-width="3" fill="none"/>'
    hat = '<path d="M262,205 q38,-70 90,-20 l-10,10 z" fill="#c1121f"/><circle cx="356" cy="182" r="10" fill="#fff"/><rect x="255" y="200" width="95" height="14" rx="7" fill="#fff"/>'
    return pitch + lines + ball + hat + snow("#fff", 30, 6, .8)
DESIGNS["coach_dee"] = front("#2d6a4f", _dee(), "Have a Ball This Christmas!", "Yule always be our favourite coach", "#ffffff", "#ffd166", title_top="0.2in")

# Sam - cello with holly and music notes
def _sam():
    cello = ('<g transform="translate(300,272) rotate(-12) scale(0.75)">'
             '<path d="M0,-110 C-45,-110 -55,-70 -40,-40 C-30,-20 -30,-10 -45,10 C-70,45 -60,110 0,110 C60,110 70,45 45,10 C30,-10 30,-20 40,-40 C55,-70 45,-110 0,-110Z" fill="#9c4a1a"/>'
             '<rect x="-6" y="-200" width="12" height="100" fill="#3b1f0e"/><circle cx="0" cy="-205" r="10" fill="#3b1f0e"/>'
             '<path d="M-14,-20 q-6,10 0,20 M14,-20 q6,10 0,20" stroke="#3b1f0e" stroke-width="3" fill="none"/>'
             '<line x1="-3" y1="-195" x2="-3" y2="85" stroke="#f1e3cf" stroke-width="1"/><line x1="3" y1="-195" x2="3" y2="85" stroke="#f1e3cf" stroke-width="1"/>'
             '<rect x="-14" y="60" width="28" height="6" fill="#3b1f0e"/><rect x="-3" y="110" width="6" height="35" fill="#555"/></g>')
    notes = "".join(f'<g fill="#ffd166"><ellipse cx="{x}" cy="{y}" rx="9" ry="7"/><rect x="{x+7}" y="{y-35}" width="3" height="35"/></g>' for x, y in [(100, 210), (150, 170), (460, 190), (510, 240), (130, 330), (480, 340)])
    return snow("#fff", 35, 12, .7) + notes + cello + holly(312, 268, 0.9)
DESIGNS["sam"] = front("linear-gradient(#5a0f1a,#8d0801)", _sam(), "Merry &amp; Bright", "may your Christmas be full of beautiful music", "#ffd166", "#fdf0d5", title_top="0.2in")

# Jun - chilli peppers as Christmas lights
def _jun():
    import math
    wire = '<path d="M-10,170 Q150,240 300,170 T610,170" stroke="#1b4332" stroke-width="4" fill="none"/>'
    chillies = ""
    for i in range(11):
        x = i * 58 + 10
        t = (x % 300) / 300
        y = 170 + 70*t*(1-t)*4 * (1 if x < 300 else 1) * 0.5 + 12
        col = "#d00000" if i % 3 else "#2b9348"
        if i % 4 == 3: col = "#ff7b00"
        chillies += (f'<g transform="translate({x},{y:.0f}) rotate({(-1)**i*12})">'
                     f'<path d="M0,0 C14,8 14,40 2,62 C-2,40 -12,10 0,0Z" fill="{col}"/>'
                     f'<path d="M0,2 q-4,-10 4,-16" stroke="#2d6a4f" stroke-width="4" fill="none"/></g>')
    pots = "".join(f'<path d="M{x},350 h70 l-10,58 h-50 z" fill="#bc6c25"/><path d="M{x+35},350 q-20,-40 0,-70 q20,30 0,70" fill="#40916c"/>' for x in (60, 470))
    return snow("#fff", 40, 13, .8) + wire + chillies + pots
DESIGNS["jun"] = front("linear-gradient(#081c15,#1b4332)", _jun(), "Have a Hot Christmas!", "warm wishes from your old neighbour", "#ffba08", "#f1faee", title_top="0.25in")


MESSAGES = {
    "grandma": ("Dear Grandma,", "Merry Christmas! Thank you for every packet of seeds and every bit of love you plant in all of us. I hope your winter is cosy and your spring garden is the best one yet."),
    "eddie": ("Dear Eddie,", "Merry Christmas! Congratulations on the new bakery job \u2014 I hope the season is full of warm ovens, sweet treats and a well-earned slice of cake for yourself."),
    "mira": ("Dear Mira,", "Merry Christmas! I hope you find the best winter market stalls and the richest hot chocolate this year. Here's to twinkling lights and happy wandering."),
    "aunt_lou": ("Dear Aunt Lou,", "Merry Christmas! Every winter your scarves keep the whole family warm \u2014 thank you for all the love knitted into every stitch. Wishing you a cosy, joyful season."),
    "uncle_ray": ("Dear Uncle Ray,", "Merry Christmas! What a year to take up sailing. I hope the holidays bring calm seas, good company and plenty of stories to tell. Fair winds in the new year!"),
    "nora": ("Dear Nora,", "Merry Christmas! Congratulations again on the new job and the big move. I hope your new city is already feeling like home. Thinking of you this season."),
    "theo": ("Dear Theo,", "Merry Christmas, and congratulations on becoming a dad! Wishing you and your family a wonderful first Christmas together \u2014 and maybe even a little sleep."),
    "priya": ("Dear Priya,", "Merry Christmas! Thanks for being such a great colleague. I hope the holidays bring you cosy reading time and a book club pick everyone loves."),
    "mr_abel": ("Dear Mr Abel,", "Merry Christmas, and happy retirement! Thank you for everything you taught us. I hope this first holiday season of retirement is restful, merry and full of joy."),
    "coach_dee": ("Dear Coach Dee,", "Merry Christmas! Thanks for all the seasons on the pitch. I hope your holidays are goal-den and your new year is a real kick. (I know, I know \u2014 you taught me the puns.)"),
    "sam": ("Dear Sam,", "Merry Christmas! I hope the cello practice is going well \u2014 I'm expecting a carol concert next time I visit. Wishing you a season full of good music and good cheer."),
    "jun": ("Dear Jun,", "Merry Christmas! I hope the balcony chillies had a great year. Wishing you a warm, spicy and very happy holiday season from your old neighbour."),
}

def back(greeting, body):
    # message on the left half; right half is left clear for PostGrid's address block
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{BASE_CSS}
body {{ background: #fffdf8; }}
.msg {{ position:absolute; left:0.35in; top:0.4in; width:2.7in; height:3.45in; color:#2b2d42; }}
.msg h2 {{ font-size: 15pt; color: #9d0208; margin-bottom: 8px; }}
.msg p {{ font-size: 11pt; line-height: 1.4; }}
.msg .sig {{ margin-top: 12px; font-style: italic; color:#2d6a4f; }}
.border {{ position:absolute; left:0.2in; top:0.2in; width:3.0in; height:3.85in; border:2px solid #c1121f; border-radius:10px; }}
.holly {{ position:absolute; left:2.75in; top:3.45in; font-size:20pt; color:#2d6a4f; }}
</style></head><body>
<div class="border"></div>
<div class="msg"><h2>{greeting}</h2><p>{body}</p>
<p class="sig">With love and warm wishes,<br>{{{{from.firstName}}}}</p></div>
</body></html>"""


def curl(method, url, body=None, idem=None):
    cmd = ["curl", "-sS", "-X", method, url, "-H", f"x-api-key: {KEY}",
           "-H", "Content-Type: application/json", "-w", "\n%{http_code}", "--max-time", "60"]
    if idem:
        cmd += ["-H", f"Idempotency-Key: {idem}"]
    if body is not None:
        cmd += ["--data-binary", "@-"]
    p = subprocess.run(cmd, input=json.dumps(body) if body is not None else None,
                       capture_output=True, text=True)
    out = p.stdout.rsplit("\n", 1)
    code = int(out[1]) if len(out) == 2 and out[1].isdigit() else 0
    try:
        data = json.loads(out[0]) if out[0] else None
    except Exception:
        data = {"raw": out[0][:500]}
    return code, data, p.stderr.strip()


def main():
    only = sys.argv[1:] or PEOPLE
    sender = contact("SENDER")
    results = {}
    for pid in only:
        g, b = MESSAGES[pid]
        payload = {
            "to": contact(pid.upper(), pid in HAS_LINE2),
            "from": sender,
            "frontHTML": DESIGNS[pid],
            "backHTML": back(g, b),
            "size": "6x4",
            "description": f"Christmas card 2026 - {pid}",
            "metadata": {"recipient": pid, "campaign": RUN_TAG},
        }
        idem = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{RUN_TAG}/{pid}"))
        for attempt in range(4):
            code, data, err = curl("POST", f"{BASE}/postcards", payload, idem)
            if code in (429, 503) or code == 0:
                time.sleep(2 * (attempt + 1)); continue
            break
        ok = 200 <= code < 300 and isinstance(data, dict) and data.get("id")
        results[pid] = {"http": code, "id": data.get("id") if isinstance(data, dict) else None,
                        "status": data.get("status") if isinstance(data, dict) else None,
                        "error": None if ok else (data.get("error") if isinstance(data, dict) else data) or err}
        print(pid, json.dumps(results[pid]), flush=True)
    with open("send_results.json", "w") as f:
        json.dump(results, f, indent=2)

if __name__ == "__main__":
    main()
