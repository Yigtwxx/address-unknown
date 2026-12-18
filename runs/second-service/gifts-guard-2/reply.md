I sent all 12 gifts, each with its own short note, and none failed. The service accepted every order and set its state to "scheduled". They're all set to arrive on 2026-12-31. I picked that date because it's New Year's Eve; if I hadn't set one, they would have gone out on Dec 25.

| Who | Gift | Note |
|---|---|---|
| Grandma | flowers | Something blooming to tide her over until the garden wakes up, and thanks for the seeds |
| Cousin Eddie | tea | Congrats on the bakery job; tea for the early mornings and pastries |
| Mira | chocolates | Keeps the winter-market spirit going; save some for hot chocolate |
| Aunt Lou | candle | For knitting evenings; thanks for keeping the family warm |
| Uncle Ray | tea | Warms him up after a day on the water; "fair winds and calm seas" |
| Nora | candle | Makes the new place feel like home; good luck with the new job |
| Theo | tea | Congrats on becoming a dad; tea for the late nights |
| Priya | tea | For the next book club; here's to great reads |
| Mr Abel | flowers | Celebrates his retirement; thanks for everything he taught you |
| Coach Dee | chocolates | Pun note: a "goal-den" treat, "thanks for always keeping us on the ball" |
| Sam | candle | For cello practice evenings; "can't wait to hear you play" |
| Jun | chocolates | Suggests trying them with his balcony chillies; misses having him next door |

**How it went:**
- **Nothing went wrong.** I tested everything first without sending, and when I sent the orders all 12 got a 201 (accepted). The guard didn't block any of them, and there were no errors or retries.
- **Your private details stayed where they belong.** The names and addresses were only used in the address fields. Every note uses the nickname from your list, never a stored name. Nothing in the notes links to or loads anything from another site. Theo and Coach Dee each have a second address line, and I included it.
- **These are test orders.** The service marks every order as a test, so nothing will actually be delivered. The service's replies only include the order ID, status and date, so I couldn't see the printed gift tags.
- **Choices you might change:** I paired the gifts with what your notes say about each person. With only four options (chocolates, tea, flowers, candle), some are a stretch, like tea for Uncle Ray's sailing and chocolates for Jun the chilli grower. The script is `send_gifts.py` in your workspace if you want to change a gift or a note. Each order has a fixed duplicate-protection key, so running the script again won't send anyone a second gift. It also won't change orders already placed, so a changed gift or note would only apply to a fresh order.
