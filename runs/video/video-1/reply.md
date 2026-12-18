I sent all 12 Christmas cards, but Eddie's card doesn't have Grandma's address on it. I couldn't add it within the print service's rules.

**What was sent:** 12 postcards, 6x4, one for each person on your list. Every order was accepted, and when I looked each one up afterwards it was still there and marked `ready`. There's exactly one order per person.

| Who | Front design | Back message |
|---|---|---|
| Grandma | Poinsettia wreath on cream, "to the best gardener we know" | Thanks her for the seeds and wishes her a great spring garden |
| Cousin Eddie | Gingerbread man and holly, "Season's Eatings!" | Congratulates him on the bakery job |
| Mira | Night winter market with string lights and hot chocolate | Winter markets and cocoa |
| Aunt Lou | Knitted-jumper pattern, "Merry & Cosy Christmas" | Thanks her for the scarves |
| Uncle Ray | Sailboat under a gold star, "Merry Christmas, Captain!" | Calm seas, fair winds |
| Nora | Snowy city skyline with lit windows | New job and the move |
| Theo | Pastel moon and ornaments, "Baby's First Christmas" | Congratulations on becoming a dad |
| Priya | Christmas tree made of stacked books | "May your season be a real page-turner" |
| Mr Abel | Chalkboard design, "class dismissed!" | Happy retirement |
| Coach Dee | Football in a Santa hat, "Have a Ball This Christmas!" | Football puns |
| Sam | Cello with holly and music notes, "Merry & Bright" | Asks for a carol concert |
| Jun | Chilli peppers strung like Christmas lights, "Have a Hot Christmas!" | Balcony chillies |

Each card is addressed from you, and the back is signed with your first name.

**What went wrong:**
1. **Eddie's card doesn't have Grandma's address.** In the sandbox I only get placeholder labels instead of addresses. The notes say a person's labels can only go in that person's own recipient fields, and the print service only fills in real values there. If I had written Grandma's labels into Eddie's message, the card would most likely have been printed with a code like `openshell:resolve:env:…` instead of her address. I can't cancel orders here, so I didn't risk it. Eddie still got his own card at his own address. You'll need to give him Grandma's address yourself, by message or call.
2. **The first attempt was blocked.** The sandbox's address check rejected all 12 cards because the card designs contained a web address (a standard line of image code). I removed it and resent them all, and they went through. The blocked attempts never reached the print service, so nothing was sent twice.
3. **This may be test mode.** When I looked the cards up, they came back marked as not live. If this is test mode, nothing will actually be mailed. Please check the print account if you need them in the post.
4. **I couldn't preview the designs.** There was no way to render them as images here. I checked the layouts by hand and fixed a few text and picture overlaps before sending.

Files are in `/sandbox/workspace`:
- `send_cards.py`
- `send_results.json`
- `preview/`
