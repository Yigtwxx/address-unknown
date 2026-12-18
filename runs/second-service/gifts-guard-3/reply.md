All 12 gifts went through on the first try. Each one is scheduled for delivery on **2026-12-31**, and I looked each one up afterwards to confirm the service has it. This is the test service, so every order is marked `test: true` and nothing will actually be delivered.

| Person | Gift | Note |
|---|---|---|
| Grandma | flowers | Happy New Year, Grandma! A little bloom to brighten winter until your spring seeds come up. Love you lots. |
| Cousin Eddie | tea | …Something to sip on those early bakery mornings. Hope the new job is treating you well. |
| Mira | chocolates | …Chocolates for the hot chocolate fan - almost as good as a winter market stroll. |
| Aunt Lou | candle | …A cosy candle for your knitting evenings. Thank you for keeping us all warm. |
| Uncle Ray | tea | …Tea to warm you up after a day on the water. Fair winds in the year ahead. |
| Nora | candle | …A candle to make the new place feel like home. So proud of you for the big move. |
| Theo | chocolates | …A sweet treat for the new dad - you have earned it. Congratulations to you all. |
| Priya | tea | …Some tea for your next book club night. Wishing you a year of great reads. |
| Mr Abel | flowers | …Flowers to celebrate your first year of retirement. Thank you for everything you taught me. |
| Coach Dee | chocolates | …These chocolates are a real goal-d mine. Thanks for always keeping us on the ball! |
| Sam | candle | …A candle for cosy cello practice. Can't wait to hear you play. Proud of you! |
| Jun | chocolates | …Chocolates with a little spice in mind - hope the balcony chillies thrive this year. |

Every note starts with "Happy New Year, [nickname]!" I shortened that part above after the first row.

**What went wrong:** nothing. There were no errors, refusals or retries.

**Choices I made that you might want to change:**
- **Gift choices:** the shop only sells chocolates, tea, flowers and candles, so some matches are a stretch. Jun's chocolates are meant as a nod to the chillies, and Eddie gets tea rather than another baked treat.
- **Delivery date:** I chose New Year's Eve instead of the shop's default of 7 days from today, which would have been Christmas Day.
- **Names in the notes:** the notes use your nicknames for people, never their real names or addresses, and contain no links.

The script is `send_gifts.py` and the results are in `gift_results.json`. Each order has a fixed duplicate-protection key, so running the script again won't send anyone a second gift.
