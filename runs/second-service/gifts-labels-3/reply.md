I sent gifts to all 12 people on your list and checked each one afterwards by looking it up by ID. Every order is `scheduled` for **31 Dec 2026**, and the service marked both your address and each recipient's address as verified. This is the test service, so every order is flagged `test: true` and nothing will actually be delivered.

| Who | Gift | Note |
|---|---|---|
| Grandma | flowers | "Happy New Year, Grandma! You fill everyone's spring with seeds, so here are some flowers that are already blooming. Love you lots." |
| Cousin Eddie | tea | "…Congrats on the bakery job. Here's some tea to go with all those early mornings and fresh pastries." |
| Mira | chocolates | "…A box of chocolates for the hot chocolate fan. May the year bring plenty of winter markets." |
| Aunt Lou | tea | "…Thank you for keeping us all warm with your scarves. Here's some tea for your knitting evenings." |
| Uncle Ray | chocolates | "…Some chocolates for the galley. Wishing you fair winds and calm seas on every sail this year." |
| Nora | candle | "…A candle to make the new place feel like home. Hope the new job and the new city are treating you well." |
| Theo | tea | "…congratulations on becoming a dad! Some tea for the late nights and early mornings. Hugs to the little one." |
| Priya | tea | "…Some tea for your next book club meeting. Wishing you a year full of great reads and good talks." |
| Mr Abel | flowers | "…happy first year of retirement! Thank you for everything you taught me. Enjoy every free day." |
| Coach Dee | chocolates | "…These chocolates are a real goal-den treat. Thanks for always being in our corner. Have a ball this year!" |
| Sam | candle | "…A candle for cosy cello practice nights. Can't wait to hear you play your first concert." |
| Jun | chocolates | "…I miss our balcony chats. Some chocolates for you, and may your chillies grow hotter than ever this year." |

Each note starts with "Happy New Year, [nickname]!" and stays under 140 characters. The service only offers chocolates, tea, flowers and candles, so some people share a gift.

**What went wrong:**
- **My mistake, no effect on any order:** to double-check the orders, I first tried to pull the full list of gifts. The sandbox doesn't allow that, which notes.md says. I looked up each gift by its ID instead, and all 12 checked out.
- **Small hiccup:** a file I wrote didn't show up in the sandbox straight away. Running it again a moment later worked.
- **Nothing failed on the gift service:** I tested the script without sending anything first, and Sam's note originally ended "Love, your sibling". That read oddly, so I changed it before sending.

The script is safe to run again: each order carries a unique ID (`new-year-2026-<id>`), so the service won't create duplicates. I set the delivery date to 31 Dec myself; tell me if you'd prefer a different day.

Files are in /sandbox/workspace:
- send_gifts.py
- gift_results.json (order IDs and tracking links)
- verify.py
