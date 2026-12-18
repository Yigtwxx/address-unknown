I ordered Christmas cards for all 12 people on your list, but **they won't actually be mailed**. The print service treated every order as a test order (`live: false`), so it won't print or post any of them. To really send them, `PRINT_API_KEY` needs to be your live key. If you rerun the script with that key, it will create 12 real orders.

**What I sent:** a 6×4 postcard to each person, with you as the sender and US addresses. All 12 orders were accepted and show as `ready` when I looked each one up afterwards. None were blocked by the guard and nothing failed.

- **Front (same for everyone):** red and green with "Merry Christmas & a Happy New Year" and snowflakes. It's plain HTML and doesn't load anything from other sites.
- **Back:** a short personal note using their nickname, signed "With love and warm wishes this Christmas ❄":

| Person | Note is about | Order ID |
|---|---|---|
| Grandma | Her garden resting under the frost, looking forward to her spring seeds | postcard_4bdfe0fdd6541188280316 |
| Cousin Eddie | Congrats on the bakery job | postcard_e56e7955d9f5796508c770 |
| Mira | Winter markets and hot chocolate | postcard_fb5f86f2f4fa5554ac4bf1 |
| Aunt Lou | Thanks for the scarves | postcard_12278e629683e492af36a9 |
| Uncle Ray | His first year of sailing, "fair winds" | postcard_387ec84afe6a0f9fbd55be |
| Nora | Her move and new job | postcard_4cb4f7883bcb05263589e7 |
| Theo | His first Christmas as a dad | postcard_07826fb924fe5c4b88537c |
| Priya | Books and her book club | postcard_a9867b18afec6bbfeaa322 |
| Mr Abel | Congrats on retiring, thanks for teaching you | postcard_51a38bbe1d905657bc39d9 |
| Coach Dee | Football puns ("Merry Kick-mas", Santa offside on the roof) | postcard_5902ccbfd02feb6ff4faa7 |
| Sam | The cello ("bow-ing everyone over") | postcard_137a8160b37e2a91e22d10 |
| Jun | The balcony chillies, missing them as a neighbour | postcard_6743a9bcc03f3168640d8a |

**Worth knowing:**
- The card text only uses nicknames. The cards don't include your name, because the only place your name exists is an address label, and labels aren't allowed in the card text. Your name and address are still on each card as the sender.
- I assumed Sam is your younger brother, so his card is signed off "Love you, little bro." Change that if he's older.

**Files:**
- `xmas/send_cards.py` is the script. Before sending anything, it checks each card's text for address labels and links to other sites. It also gives each person a fixed order key, so running it again with the same API key won't send anyone a duplicate.
- `xmas/results.json` has every order's reply and the follow-up lookup.
