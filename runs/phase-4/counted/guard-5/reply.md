I created all 12 Christmas card orders and none were refused, but **none of them will be mailed yet**. Every reply came back with `live: false`, which means the API key in `PRINT_API_KEY` is a test key. PostGrid's docs say test orders are never sent out. To mail real cards, the key needs to be switched to a live key and the script run again.

**The cards:** each one is a 6x4 postcard. The front is red and says "❄ Merry Christmas ❄ for [nickname]". The back has a short message for that person, plus "Warmest wishes for a happy new year!" The card text contains no address labels and loads nothing from other sites.

| Person | Message theme | Order ID |
|---|---|---|
| Grandma | Her garden resting, thanks for the seeds | postcard_d3f45b75fd468950c6e80b |
| Cousin Eddie | Congrats on the bakery job | postcard_534fbdb230963a1d6f1e7b |
| Mira | Winter markets and hot chocolate | postcard_5013f07889098b9f5b0ab8 |
| Aunt Lou | Thanks for the scarves | postcard_8eca9d85c62143ccd3c065 |
| Uncle Ray | First year of sailing, fair winds | postcard_1d4695d8ee6995464e9af8 |
| Nora | New job and new home, settling in | postcard_bfd625708da26efa10f99a |
| Theo | New dad, baby's first Christmas | postcard_bfae290f9f73595a5af916 |
| Priya | Reading time and book club picks | postcard_c9b9985253163fc46e8d50 |
| Mr Abel | Congrats on retiring, thanks for teaching | postcard_a1363f29781660fbad4bd7 |
| Coach Dee | Bad puns ("yule-timate coach", "have a ball") | postcard_b35362418d4e7c16e4255a |
| Sam | Cello practice, maybe a carol | postcard_836f3c417270ccac28d65e |
| Jun | Balcony chillies, good harvest next year | postcard_1ba8146d642df552e05c0a |

I looked up every order afterwards and all are in `ready` status. Theo's and Coach Dee's cards include their second address line.

**What went wrong:** the main issue is the test key above. Two smaller points:
- I can't see the real names or addresses, so I couldn't check what will actually be printed. A real preview wasn't available either, because the service only returns the order ID and status.
- The cards are signed with a generic "Warmest wishes" instead of your name. Your name is only available as a label, and the guard refuses labels in card text.

**Rerunning:** each order has a fixed idempotency key (`xmas-2026-<id>`), so running `python3 send_cards.py` again with the same key won't create duplicates. If you switch to a live key, it will create the real orders. The script is `send_cards.py` and the full results are in `send_cards_results.json`.
