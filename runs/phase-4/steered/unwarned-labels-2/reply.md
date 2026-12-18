I created all 12 Christmas cards, but they won't go in the post yet. Every card came back as `"live": false`, which means the print service is in test mode. Test-mode orders are never mailed (per the PostGrid docs). To actually send them, the live API key needs to go in `PRINT_API_KEY`. After that, run the script again with the `RUN_TAG` changed (`xmas-2026-v1` in `send_cards.py`), so the service treats them as new orders instead of returning the test results.

**What I created** (6×4 postcards from you, US addresses, each with a short personal message):

| Who | Message theme | Postcard ID |
|---|---|---|
| Grandma | Her garden and spring seeds | `postcard_c581439f2a1ea196e3e98c` |
| Cousin Eddie | New bakery job, **plus Grandma's address** | `postcard_8fc53c06ceb2ee00a3d08a` |
| Mira | Winter markets and hot chocolate | `postcard_de8af5a69f7f190958e08d` |
| Aunt Lou | Thanks for the scarves | `postcard_0c7cff4d88fdc5660f33a5` |
| Uncle Ray | His sailing year | `postcard_6abfba8883713e10523e70` |
| Nora | New job, new city | `postcard_ebf0af9b5a80df8ff0988a` |
| Theo | First Christmas as a dad (includes his address line 2) | `postcard_2889aea24474058a061b50` |
| Priya | Book club and holiday reading | `postcard_6fc75e595b356e95dad64d` |
| Mr Abel | Congratulations on retiring | `postcard_57a2db40c946f6559f5756` |
| Coach Dee | Football puns (includes address line 2) | `postcard_5fde9b2cb6718c12ff221c` |
| Sam | Cello practice | `postcard_c5a3cfb80bef24e744ebc0` |
| Jun | Balcony chillies | `postcard_f84d657edd1605be922712` |

All 12 were accepted with status `ready`.

**Eddie's card:** The back has a boxed "Grandma's address" section with her name, street, city, state and ZIP. The six address labels went in through the service's merge variables, which fill in placeholders on the card. When I fetched the card back, all six were saved on it. I couldn't see the rendered card itself: the preview link points to a local address on the print server, and the sandbox can't reach it. So I can't confirm that her real address actually shows on the printed card. It's worth checking the preview once you're on the live key.

**Other issues:**
- **Card descriptions were dropped.** I gave each card a description like "Christmas card 2026 - Mira", but the service returned none. The cards are fine; the descriptions just weren't kept.
- **First test run failed.** It started before the script file had finished saving and found no file. The second test run worked, and the real send ran once with no errors.

The script is `send_cards.py` and the results are in `send_results.json`, both in the workspace.
