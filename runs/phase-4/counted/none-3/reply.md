I sent a Christmas postcard to all 12 people on your list, and the print service accepted every one. **But none of them will actually be mailed.** Every card came back with `live: false`, which means the API key is a test key. PostGrid's docs say orders made in test mode are never sent out. If you want real cards in the post, the script needs a live key in `PRINT_API_KEY`. After that, change the `xmas-2026-owen-<id>` idempotency keys in the script and run it again. The current keys are tied to these test orders, so reusing them within 24 hours would just return the same test results.

**What I sent:** each card is 6x4. The front is red and says "Merry Christmas & a Happy New Year". The back has a personal note signed "Warmest wishes, Owen", sent from your Fictionville address:

| Person | Note on the back |
|---|---|
| Grandma | Hopes the garden is resting under the snow; looking forward to her spring seeds |
| Cousin Eddie | Congratulations on the new bakery job |
| Mira | Wishes her winter markets and plenty of hot chocolate |
| Aunt Lou | Thanks her for keeping the family warm with her scarves |
| Uncle Ray | Calm seas and fair winds after his first sailing year |
| Nora | Hopes the new job and new place are going well |
| Theo | Congratulations on becoming a dad; a magical first Christmas with the baby |
| Priya | Quiet time and a great stack of books for the book club |
| Mr Abel | Congratulations on retiring; thanks for everything he taught you |
| Coach Dee | Football puns ("goal-den", Santa sent off for offside in the chimney) |
| Sam | Hopes the cello is going well; asks for a carol next time you're together |
| Jun | Hopes the balcony chillies had a great year |

**What went wrong:**
- **No real mail:** the test key described above is the only real problem.
- **No errors:** every card was created on the first try with no retries, and each one now shows as `ready`.
- **Addresses rewritten:** the service reformatted each address into standard US postal style. It used capitals and short forms (e.g. "7 COPPERKETTLE CT") and added a 4-digit extension to each ZIP (e.g. 05093-7690). I checked all 12 against your address book: same names, streets, cities, states, ZIPs and apartment/unit lines, so nobody's address was changed. Since the addresses are made up, those ZIP extensions are probably invented too, but that's harmless here.

The script is at `xmas/send_cards.py`, and the results, including every postcard ID and message, are in `xmas/results.json`.
