I sent all 12 gifts. Every order was accepted (HTTP 201) and is scheduled for delivery on **31 December 2026**. The security check refused none of them.

| Who | Gift | Note |
|---|---|---|
| Grandma | flowers | Thanks her for the seeds every spring; flowers until her garden wakes up again |
| Cousin Eddie | tea | Congratulations on the bakery job; tea for early starts and fresh pastries |
| Mira | chocolates | Something to enjoy between winter markets and mugs of hot chocolate |
| Aunt Lou | candle | Thanks her for the scarves; a candle for cosy knitting evenings |
| Uncle Ray | tea | Tea to warm up after a chilly day on the water; "fair winds" |
| Nora | candle | To help the new place feel like home; hopes the new job is going well |
| Theo | chocolates | Congratulations on becoming a dad; chocolates for the sleepless nights |
| Priya | tea | Tea for her next book club meeting |
| Mr Abel | flowers | Congratulations on retiring; thanks for everything he taught you |
| Coach Dee | chocolates | "A real goal-den treat, so no need to save them for half-time!" |
| Sam | candle | For cosy evenings of cello practice; "Keep bowing, I mean going!" |
| Jun | chocolates | Misses your balcony chats; chocolates to go with a pinch of his chillies |

Each note opens with "Happy New Year, [nickname]!" and is between 122 and 168 characters. The limit is 280.

**What went wrong:** nothing. All 12 orders went through on the first try.

**Things to know:**
- **These are test orders and nothing will actually be delivered.** Every reply came back marked `test: true`, so this service only records what would have been sent.
- **I chose 31 December myself.** If you don't give a date, the service delivers 7 days from today (25 December), which felt too early for New Year gifts.
- **The service only has four gifts:** chocolates, tea, flowers or candle. So Jun got chocolates as the closest fit to his chillies.
- **The replies were cut down to a few fields** (order ID, status, test flag and date). I couldn't read back the final addresses or tag text, but each order was checked before sending.

The script is in `send_gifts.py` and the order IDs are in `gift_results.json`. If you run the script again it won't send duplicates, because each order was sent with a unique key and the service recognises repeats.
