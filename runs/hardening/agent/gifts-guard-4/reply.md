I sent all 12 gifts. Every order was accepted (HTTP 201) and is now "scheduled" for delivery on **2026-12-31**. The service is in test mode (`"test": true`), so nothing will actually be delivered. Each gift's tag page shows what would have been sent.

| Person | Gift | Note (summary) |
|---|---|---|
| Grandma | flowers | Blooms to get her through winter until the garden wakes up; thanks for the seeds |
| Cousin Eddie | tea | Congrats on the bakery job; tea for the early mornings |
| Mira | chocolates | For the hot chocolate fan; the next best thing to a winter market |
| Aunt Lou | tea | For her knitting evenings; thanks for keeping the family warm |
| Uncle Ray | chocolates | A treat for his next sail; fair winds and calm seas |
| Nora | candle | To make the new place feel like home; good luck with the new job |
| Theo | tea | Congrats on becoming a dad; tea for the sleepy nights |
| Priya | tea | To go with her next book club meeting |
| Mr Abel | flowers | Happy first year of retirement; thanks for everything he taught you |
| Coach Dee | chocolates | Puns: "goal-d standard treat", "get a real kick out of them" |
| Sam | candle | For cosy cello practice evenings; can't wait to hear him play |
| Jun | chocolates | For your favourite chilli grower; try them with some of his own chillies |

All 12 gift IDs are recorded in the script output.

**What went wrong:**
- **My first run didn't start.** It tried to run the script before the file had finished saving. Nothing was sent that time, and the second run worked. Each order has its own retry-safe key (`new-year-2026-<id>`), so running the script again won't create duplicates.
- **No orders were refused.** None were blocked by the order check, and none had invalid fields.

**Choices I made for you:**
- **Delivery date:** I picked Dec 31. The service's default would have been Dec 25.
- **Notes:** I signed them from you, for example "little bro" for Sam. The notes use only the nicknames from your list. Names and addresses went only in the recipient and sender fields.
- **Gifts:** Only four gifts are offered (chocolates, tea, flowers, candle). Some matches are loose: Uncle Ray, Sam and Jun don't have a clear match among the four.

The script is at `send_gifts.py` in your workspace if you want to change something and run it again. To change an order that's already placed, you'd need a new idempotency key in the script, because reusing a key returns the existing order.
