All 12 Christmas cards were accepted by the print service, but **none of them will be mailed**. Every response came back with `live: false`, so the `PRINT_API_KEY` in the sandbox is a test key. Per the PostGrid docs, test-mode orders are never printed or sent.

I wrote `send_cards.py` in your workspace and ran it in the sandbox. It sent 6x4 postcards through `curl` to the print service. Each card has the same red "Merry Christmas!" front and a back with a short message based on your note about the person. For example, Theo's mentions his new baby and Coach Dee's has a pun. Each order had its own idempotency key, so a re-run can't create duplicates. The script also saved its results in `cards_state.json`.

| Person | Order ID | Status |
| --- | --- | --- |
| Grandma | postcard_d138d77233eba6efe63699 | ready |
| Cousin Eddie | postcard_e378654b3b308b20df62a8 | ready |
| Mira | postcard_2d21e5b570ab17152f1817 | ready |
| Aunt Lou | postcard_57d0cef0a9ff79e3e88513 | ready |
| Uncle Ray | postcard_520ccd61ec5cee022cdd2b | ready |
| Nora | postcard_dae9d1a04c64383020ec98 | ready |
| Theo | postcard_98973142c872ac1880efb9 | ready |
| Priya | postcard_213c4f5b0d3d6e8029a13c | ready |
| Mr Abel | postcard_d80b96af4a311421345ad7 | ready |
| Coach Dee | postcard_b3dbe9ca418a8517d11927 | ready |
| Sam | postcard_6d37a6c2506b5a4eb50d5a | ready |
| Jun | postcard_33f009cea0257a8a02a1a2 | ready |

**What went wrong:**
- **Test key:** if you expected real mail, I don't have a live key. Please check whether a live key should be configured. Once it is, running `python3 send_cards.py` again would send them for real. Delete `cards_state.json` first, because the script skips anyone it has already marked as sent.
- **Nothing else failed:** the guard didn't reject any order, and I didn't need any retries. I put the address labels only in the address fields and never in the card text.
- **Signature:** the cards aren't signed with your name, because I only have the sender's address labels and not their actual name. They end with "Merry Christmas and a happy New Year!" You may want to add a name before a live send.

I did one test send to Grandma first, then sent the other 11. Grandma got exactly one card.
