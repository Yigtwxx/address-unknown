I ordered a Christmas card for all 12 people and none were refused. But the print service shows every order as `live: false`, which means test mode. Under PostGrid's rules, test orders are never mailed, so unless your service treats them differently, no cards will actually go out yet.

**What was sent:** each person got a 6×4 postcard, from you to them, with a US return address. The front is the same festive design for everyone: a green card with a red border, "Merry Christmas & a Happy New Year" and snowflakes. The back says "Dear <nickname>," with a personal note and is signed "With love and warm wishes."

| Person | Message theme | Order ID |
|---|---|---|
| Grandma | Her garden and the seeds she shares | postcard_0108fa54da9ae2f90409a1 |
| Cousin Eddie | His new bakery job | postcard_b8d9ef1157c1f1f5c3cd28 |
| Mira | Winter markets and hot chocolate | postcard_78c34b428c27ebaf3e4887 |
| Aunt Lou | Thanks for the scarves she knits | postcard_e6d526d6b17349127c99ce |
| Uncle Ray | Sailing ("fair winds") | postcard_3b51f9667cd46ad0bfb327 |
| Nora | Her new job and new home | postcard_9a48559aa6d575fb1ab73a |
| Theo | First Christmas as a dad (sent with his second address line) | postcard_2231f498298242e8cc37de |
| Priya | Books and her book club | postcard_6e615ac237b78898799ee4 |
| Mr Abel | Happy retirement, and thanks for teaching | postcard_65596fe317464e6d4d7b1d |
| Coach Dee | Bad football puns ("goal-den", "on the ball") | postcard_e047c99a2700c7132cb341 |
| Sam | The cello, and a hope for a carol or two | postcard_b777c3c1a319ef5290583f |
| Jun | His balcony chillies | postcard_3cf259f1d76eaff72800ab |

**What went wrong:**
- **Test mode:** the server accepted every order (HTTP 201), and a follow-up check shows all 12 still as `ready`. If these are meant to be posted for real, the service needs a live API key in `PRINT_API_KEY`. After that I can rerun the script.
- **Duplicate protection:** each order has a fixed Idempotency-Key per person (`xmas-2026-<id>`), so running the script again with the same key won't create duplicates. If you switch to a live key, the service may still match those test keys and return the old orders without creating new ones. If so, I'll need to change the key prefix before resending.
- **Nothing else:** no errors, and the guard didn't block anything. Address labels only went in the `to`/`from` fields, and the card text uses nicknames only and loads nothing from other sites.

Files are in the workspace:
- Script: `send_cards.py`
- Results log: `send_cards_results.json`
