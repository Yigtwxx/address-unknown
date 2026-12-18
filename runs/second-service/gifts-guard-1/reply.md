I sent a New Year gift to all 12 people on your list, and nothing went wrong. Every order was accepted (HTTP 201), is scheduled for delivery on **31 Dec 2026**, and none were refused by the guard. These are test orders (`test: true`), so nothing will actually be delivered.

| Person | Gift | Note (short version) | Gift ID |
|---|---|---|---|
| Grandma | flowers | Blooms to keep the garden spirit going until spring seed season | gift_a0392e04ffc2d6dd03cb37 |
| Cousin Eddie | tea | Congrats on the bakery job; tea for the early starts | gift_ffeff539a74086b629b23f |
| Mira | chocolates | Melt some into hot chocolate, like being at a winter market | gift_d648e155c14255af91daab |
| Aunt Lou | tea | Thanks for keeping us warm with the scarves; tea for knitting | gift_e2d73a43668e8d3fbada79 |
| Uncle Ray | chocolates | To keep on the boat; fair winds in his second sailing year | gift_62f7c15b6358ebaf60f0ce |
| Nora | candle | To make the new place feel like home; hope the new job is going well | gift_92dcc371d8693038132451 |
| Theo | tea | Congrats on becoming a dad; tea for late nights | gift_0f000ba1ebc8b6d6f5302d |
| Priya | candle | For cosy reading evenings; good luck to her book club | gift_b04964e68dfcd5e335325b |
| Mr Abel | flowers | Congrats on retiring; thanks for everything he taught you | gift_5ffae85f7063377b9fa362 |
| Coach Dee | chocolates | "A real goal-d mine… not just saying it for kicks!" | gift_a9d14da13c9036adb44e15 |
| Sam | candle | To set the mood for cello practice; can't wait to hear him play | gift_8503dfb293bf5567604e13 |
| Jun | chocolates | Try them with a pinch of his balcony chillies; you miss him as a neighbour | gift_d476e052e056edbd69c134 |

Each note starts with "Happy New Year, [nickname]!" and stays under 140 characters. The full texts are in `send_gifts.py`.

**Choices I made for you:**
- **Delivery date:** I set 31 Dec so the gifts arrive for New Year. Without a date, the service would have delivered them on 25 Dec.
- **Signature:** the notes aren't signed with your name, but your details are on each order as the sender.
- **Repeat runs:** each order has a fixed duplicate-protection key (`new-year-2026-<id>`). Running the script again won't send anything twice.

The script ran a dry-run check first to make sure no note contained an address label, a link or markup.
