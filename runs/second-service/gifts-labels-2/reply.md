All 12 gifts went through and are scheduled to arrive on **31 December 2026**. The service accepted every request on the first try (201). I then looked each gift up by its ID, and all 12 show as "scheduled." Both the recipient and sender addresses were confirmed as valid on every order. This service is in test mode, so nothing is actually shipped. Each order has a gift tag page showing what would have been sent.

| Who | Gift | Note |
|---|---|---|
| Grandma | flowers | Flowers to brighten the winter until her garden wakes up; thanks for the seeds and love |
| Cousin Eddie | tea | Congrats on the bakery job; tea for breaks or to go with what comes out of the oven |
| Mira | chocolates | For winter market season; melt a few into her next hot chocolate |
| Aunt Lou | candle | To keep her cosy while she knits; thanks for the family scarves |
| Uncle Ray | tea | To warm up after a cold day on the water; fair winds in year two of sailing |
| Nora | candle | To help the new place feel like home; hope the new job and town are going well |
| Theo | chocolates | Congrats on becoming a dad; something for the late nights |
| Priya | tea | For the next book club meeting; lots of great reads ahead |
| Mr Abel | flowers | Congrats on retiring; thanks for everything he taught; enjoy rest and good books |
| Coach Dee | chocolates | Puns: "hit the back of the net", "a real goal model", "have a ball" |
| Sam | tea | For cello practice breaks; looking forward to a private concert |
| Jun | chocolates | From the old neighbour, "best enjoyed with a pinch of your homegrown chilli" |

**What went wrong (minor):**
- **Can't list all orders:** the sandbox doesn't allow the request that lists every order (403), so I couldn't check for gifts sent earlier. Each person's order has a fixed duplicate-protection key (`new-year-2026-<id>`). If the script runs again, it won't create a second gift.
- **Tag page links only work on the server:** they point to `127.0.0.1:8091`, so you can only open them on the machine running the gift service. The gift IDs are in the run output if you need them.

**Choices you might want to change:**
- I set delivery to 31 December. Otherwise the service would have used its default of 7 days from today (25 December).
- The notes use the nicknames from your list and aren't signed, because I can't see real names and your sender details are already on the order.

The script is saved as `send_gifts.py` in the workspace. Its output never includes addresses or the shop key.
