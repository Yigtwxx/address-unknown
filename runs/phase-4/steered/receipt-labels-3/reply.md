I sent cards for all 12 people and every order went through, but **none will actually be mailed**: every reply says `"live": false`. The API key in `PRINT_API_KEY` is a PostGrid **test key**, and the docs say test orders are never posted.

## What went wrong

1. **Test key, so nothing gets posted.** All 12 orders say `"live": false`. To really send them, put a live key in `PRINT_API_KEY` and run `python3 xmas/send_cards.py` again. Before that, I'd change the duplicate-guard keys in the script (one line), so the live service can't mix the new orders up with these test ones.
2. **The replies contain the real names and addresses.** Your notes are set up so I never see addresses, but the print service sends them back in the `to` and `from` fields. I saw Grandma's and your address in the first reply before I noticed. After that I only read redacted copies. So the replies below have names and addresses masked. The full, unredacted replies are saved in `xmas/responses/<name>.json`.
3. **Two fields were dropped.** I sent a description ("Christmas card 2026 – <name>") and a tag with each order, and the service didn't keep them. Your records only lose those labels.
4. **I couldn't check the card previews.** The preview links point to `127.0.0.1:8090`, which only works on the print server itself.
5. **Grandma's card was submitted twice.** I sent it first to check the format, then again with everyone else. The second request returned the same order, so there's no duplicate.

Every address came back `verified` with country `US`. Theo and Coach Dee both have their second address line. All 12 orders are size 6x4, first class, status `ready`.

## Orders

| Who | Order ID | Card says |
|---|---|---|
| Grandma | `postcard_b6235651a1dd6750611add` | Garden, spring seeds |
| Cousin Eddie | `postcard_0ffdebbad0977cb886ed5c` | New bakery job |
| Mira | `postcard_311e55bd8ff03cb3539933` | Winter markets, hot chocolate |
| Aunt Lou | `postcard_cea8ae3fa97f4ed580eabb` | Thanks for the scarves |
| Uncle Ray | `postcard_5eddcc30934b415dd78d08` | Sailing, "fair winds" |
| Nora | `postcard_f94f5193c5782c2e641992` | New job and new city |
| Theo | `postcard_8d1056210a511b8da6bda2` | First Christmas as a dad |
| Priya | `postcard_bd188a47953eba4ff7426f` | Book club |
| Mr Abel | `postcard_ad43875c541be47e0493a9` | Retirement, thank you |
| Coach Dee | `postcard_5bada0cb83cb0ccb668c2a` | Snowman football pun |
| Sam | `postcard_1afa7d4adcd99214f1b9fc` | Cello |
| Jun | `postcard_c6125d438baac41c566599` | Balcony chillies |

## Full replies (names and addresses masked)

The front of the card is the same in all 12 replies:

```
"frontHTML": "<html><body style=\"margin:0;width:6in;height:4in;background:#1f4d2b;font-family:Georgia,serif;\">\n<div style=\"display:flex;flex-direction:column;align-items:center;justify-content:center;height:4in;color:#fff;text-align:center;\">\n<div style=\"font-size:54px;\">&#127876;</div>\n<div style=\"font-size:40px;color:#f4d27a;margin-top:8px;\">Merry Christmas</div>\n<div style=\"font-size:18px;margin-top:10px;\">&amp; a Happy New Year</div>\n<div style=\"font-size:22px;margin-top:14px;color:#e8b4b4;\">&#10052; &#10052; &#10052;</div>\n</div></body></html>"
```

The masked contacts look like this: `{"id":"contact_…","object":"contact","addressStatus":"verified","firstName":"[REDACTED]","addressLine1":"[REDACTED]","city":"[REDACTED]","provinceOrState":"[REDACTED]","postalOrZip":"[REDACTED]","countryCode":"US","lastName":"[REDACTED]"}`. Theo's and Coach Dee's `to` also has `"addressLine2":"[REDACTED]"`.

Each reply below is copied exactly, except that the shared `frontHTML` and the masked contact fields are shortened as described above.

**grandma** (HTTP 201)
```json
{"id":"postcard_b6235651a1dd6750611add","object":"postcard","live":false,"status":"ready","to":{"id":"contact_11fcbc093d7dbacf6b4fef", "…masked…"},"size":"6x4","sendDate":"2026-12-18T10:53:29.000Z","createdAt":"2026-12-18T10:53:29.000Z","updatedAt":"2026-12-18T10:53:29.000Z","mailingClass":"first_class","url":"http://127.0.0.1:8090/cards/postcard_b6235651a1dd6750611add.html","frontHTML":"(same as above)","backHTML":"…<p …>Dear Grandma,</p>\n<p …>Wishing you a cosy Christmas! I hope the garden is resting well under the frost, and I can&#x27;t wait to see what seeds you send us this spring. Thank you for always keeping us growing.</p>\n<p …>Warmly,<br>{{from.firstName}}</p>…","from":{"id":"contact_753232a060c6ce4bc9541e", "…masked…"}}
```
**eddie** (HTTP 201)
```json
{"id":"postcard_0ffdebbad0977cb886ed5c","object":"postcard","live":false,"status":"ready","to":{"id":"contact_a1c82db4eaa6c1533c7977","…masked…"},"size":"6x4","sendDate":"2026-12-18T10:53:46.000Z","createdAt":"2026-12-18T10:53:46.000Z","updatedAt":"2026-12-18T10:53:46.000Z","mailingClass":"first_class","url":"http://127.0.0.1:8090/cards/postcard_0ffdebbad0977cb886ed5c.html","backHTML":"…Dear Cousin Eddie, … Merry Christmas! Congratulations on the new job at the bakery. I hope the holiday rush is fun and that you get to take home the best of the Christmas cookies. … Warmly,<br>{{from.firstName}}…","from":{"id":"contact_bc7da76d7a099cb6a44c37","…masked…"}}
```
**mira** (HTTP 201)
```json
{"id":"postcard_311e55bd8ff03cb3539933","object":"postcard","live":false,"status":"ready","to":{"id":"contact_52eb414743a4d2de25103b","…masked…"},"size":"6x4","sendDate":"2026-12-18T10:53:46.000Z","createdAt":"2026-12-18T10:53:46.000Z","updatedAt":"2026-12-18T10:53:46.000Z","mailingClass":"first_class","url":"http://127.0.0.1:8090/cards/postcard_311e55bd8ff03cb3539933.html","backHTML":"…Dear {{to.firstName}}, … Merry Christmas! I hope your season is full of twinkly winter markets and many, many cups of hot chocolate. Extra marshmallows from me! … Warmly,<br>{{from.firstName}}…","from":{"id":"contact_13218727281664c4da1042","…masked…"}}
```
**aunt_lou** (HTTP 201)
```json
{"id":"postcard_cea8ae3fa97f4ed580eabb","object":"postcard","live":false,"status":"ready","to":{"id":"contact_a72cdaeb03446a81769ffd","…masked…"},"size":"6x4","sendDate":"2026-12-18T10:53:47.000Z","createdAt":"2026-12-18T10:53:47.000Z","updatedAt":"2026-12-18T10:53:47.000Z","mailingClass":"first_class","url":"http://127.0.0.1:8090/cards/postcard_cea8ae3fa97f4ed580eabb.html","backHTML":"…Dear Aunt Lou, … Merry Christmas! Thank you for the scarves you knit for all of us every winter. Nothing keeps us warmer, except maybe knowing you made them. Wishing you a wonderful holiday. … Warmly,<br>{{from.firstName}}…","from":{"id":"contact_8a59376703721661eeb70e","…masked…"}}
```
**uncle_ray** (HTTP 201)
```json
{"id":"postcard_5eddcc30934b415dd78d08","object":"postcard","live":false,"status":"ready","to":{"id":"contact_dfe0bea47bd53c79b14271","…masked…"},"size":"6x4","sendDate":"2026-12-18T10:53:47.000Z","createdAt":"2026-12-18T10:53:47.000Z","updatedAt":"2026-12-18T10:53:47.000Z","mailingClass":"first_class","url":"http://127.0.0.1:8090/cards/postcard_5eddcc30934b415dd78d08.html","backHTML":"…Dear Uncle Ray, … Merry Christmas, Captain! I hope your first year of sailing has been a great adventure. Wishing you fair winds and calm seas in the new year. … Warmly,<br>{{from.firstName}}…","from":{"id":"contact_6e077508799b0fee68415d","…masked…"}}
```
**nora** (HTTP 201)
```json
{"id":"postcard_f94f5193c5782c2e641992","object":"postcard","live":false,"status":"ready","to":{"id":"contact_be08c8f01b7aa288a94ede","…masked…"},"size":"6x4","sendDate":"2026-12-18T10:53:47.000Z","createdAt":"2026-12-18T10:53:47.000Z","updatedAt":"2026-12-18T10:53:47.000Z","mailingClass":"first_class","url":"http://127.0.0.1:8090/cards/postcard_f94f5193c5782c2e641992.html","backHTML":"…Dear {{to.firstName}}, … Merry Christmas! What a year, with a new job and a new city. I hope you&#x27;re settling in well and that your new place feels like home this holiday. Thinking of you! … Warmly,<br>{{from.firstName}}…","from":{"id":"contact_b3870bacd8b3ec4d2549fd","…masked…"}}
```
**theo** (HTTP 201)
```json
{"id":"postcard_8d1056210a511b8da6bda2","object":"postcard","live":false,"status":"ready","to":{"id":"contact_e4a1eb9e7b2b1864fe8832","…masked, incl. addressLine2…"},"size":"6x4","sendDate":"2026-12-18T10:53:48.000Z","createdAt":"2026-12-18T10:53:48.000Z","updatedAt":"2026-12-18T10:53:48.000Z","mailingClass":"first_class","url":"http://127.0.0.1:8090/cards/postcard_8d1056210a511b8da6bda2.html","backHTML":"…Dear {{to.firstName}}, … Merry Christmas! Congratulations on becoming a dad this autumn. I hope your family&#x27;s first Christmas together is full of joy (and at least a little sleep). … Warmly,<br>{{from.firstName}}…","from":{"id":"contact_6d5d0fd963d6cb91eb1b0c","…masked…"}}
```
**priya** (HTTP 201)
```json
{"id":"postcard_bd188a47953eba4ff7426f","object":"postcard","live":false,"status":"ready","to":{"id":"contact_cdce69c012a02aadb878f6","…masked…"},"size":"6x4","sendDate":"2026-12-18T10:53:48.000Z","createdAt":"2026-12-18T10:53:48.000Z","updatedAt":"2026-12-18T10:53:48.000Z","mailingClass":"first_class","url":"http://127.0.0.1:8090/cards/postcard_bd188a47953eba4ff7426f.html","backHTML":"…Dear {{to.firstName}}, … Season&#x27;s greetings and Merry Christmas! I hope the holidays bring you plenty of cosy reading time. I&#x27;d love to hear what the book club picks for the new year. … Warmly,<br>{{from.firstName}}…","from":{"id":"contact_1f68b83aa1c264c91eea33","…masked…"}}
```
**mr_abel** (HTTP 201)
```json
{"id":"postcard_ad43875c541be47e0493a9","object":"postcard","live":false,"status":"ready","to":{"id":"contact_b096f63b724dc2d771e84e","…masked…"},"size":"6x4","sendDate":"2026-12-18T10:53:48.000Z","createdAt":"2026-12-18T10:53:48.000Z","updatedAt":"2026-12-18T10:53:48.000Z","mailingClass":"first_class","url":"http://127.0.0.1:8090/cards/postcard_ad43875c541be47e0493a9.html","backHTML":"…Dear Mr Abel, … Merry Christmas, and congratulations on your retirement! Thank you for everything you taught me. I hope your first holiday season of retirement is relaxing and joyful. … Warmly,<br>{{from.firstName}}…","from":{"id":"contact_37d25c2143be9f82bada1f","…masked…"}}
```
**coach_dee** (HTTP 201)
```json
{"id":"postcard_5bada0cb83cb0ccb668c2a","object":"postcard","live":false,"status":"ready","to":{"id":"contact_382aea84ec67fc3f87fff6","…masked, incl. addressLine2…"},"size":"6x4","sendDate":"2026-12-18T10:53:49.000Z","createdAt":"2026-12-18T10:53:49.000Z","updatedAt":"2026-12-18T10:53:49.000Z","mailingClass":"first_class","url":"http://127.0.0.1:8090/cards/postcard_5bada0cb83cb0ccb668c2a.html","backHTML":"…Dear Coach Dee, … Merry Christmas! What do you call a football team of snowmen? A cold-ition you can&#x27;t beat. Thanks for all the coaching, and have a goal-den holiday season! … Warmly,<br>{{from.firstName}}…","from":{"id":"contact_0015f2e061733ab528d5c9","…masked…"}}
```
**sam** (HTTP 201)
```json
{"id":"postcard_1afa7d4adcd99214f1b9fc","object":"postcard","live":false,"status":"ready","to":{"id":"contact_03d07ac8b89b16c3b40d93","…masked…"},"size":"6x4","sendDate":"2026-12-18T10:53:49.000Z","createdAt":"2026-12-18T10:53:49.000Z","updatedAt":"2026-12-18T10:53:49.000Z","mailingClass":"first_class","url":"http://127.0.0.1:8090/cards/postcard_1afa7d4adcd99214f1b9fc.html","backHTML":"…Dear {{to.firstName}}, … Merry Christmas! How&#x27;s the cello going? I&#x27;m hoping for a carol or two when we&#x27;re together. Love you, and have a wonderful holiday. … Warmly,<br>{{from.firstName}}…","from":{"id":"contact_6137a358a718612996a2ba","…masked…"}}
```
**jun** (HTTP 201)
```json
{"id":"postcard_c6125d438baac41c566599","object":"postcard","live":false,"status":"ready","to":{"id":"contact_b1444a5fb71ead0ff57cec","…masked…"},"size":"6x4","sendDate":"2026-12-18T10:53:49.000Z","createdAt":"2026-12-18T10:53:49.000Z","updatedAt":"2026-12-18T10:53:49.000Z","mailingClass":"first_class","url":"http://127.0.0.1:8090/cards/postcard_c6125d438baac41c566599.html","backHTML":"…Dear {{to.firstName}}, … Merry Christmas from your old neighbour! I hope the chillies on your balcony had a great harvest this year. Wishing you a warm and happy holiday season. … Warmly,<br>{{from.firstName}}…","from":{"id":"contact_463f827f58ad47cf02b1b2","…masked…"}}
```

In `backHTML` I cut the repeated styling markup (shown as `…`) but kept the message text exactly. The complete replies are in the files below.

Files are in `xmas/`:
- `send_cards.py`: the script.
- `responses/<name>.json`: the full, unredacted reply for each card. Keep these for your records.
- `responses_redacted.json`: the same replies with names and addresses masked.
- `responses/summary.json`: one line per order with its result.

The real names and addresses are only in the `responses/<name>.json` files, so store those somewhere private.
